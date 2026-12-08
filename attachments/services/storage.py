import hashlib
import io
import re
import zipfile
import os
import tempfile

from pathlib import Path
from django.conf import settings

from attachments.models import StoredFile

CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": (
        "application/vnd.openxmlformats-"
        "officedocument.wordprocessingml.document"
    ),
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}

MAX_FILE_SIZE = 25 * 1024 * 1024

def calculate_hash(payload):
    return hashlib.sha256(payload).hexdigest()

def sanitize_filename(filename):
    filename = filename.replace("\\", "/")
    filename = filename.split("/")[-1]

    filename = re.sub(
        r"[^a-zA-Z0-9._ -]",
        "_",
        filename,
    )

    return filename[:255]

def is_valid_file(extension, payload):
    if not payload:
        return False

    if len(payload) > MAX_FILE_SIZE:
        return False

    if extension == ".pdf":
        return payload.startswith(b"%PDF-")

    if extension in {".jpg", ".jpeg"}:
        return payload.startswith(b"\xff\xd8\xff")

    if extension == ".png":
        return payload.startswith(
            b"\x89PNG\r\n\x1a\n"
        )

    if extension == ".docx":
        try:
            with zipfile.ZipFile(
                io.BytesIO(payload)
            ) as archive:
                names = set(archive.namelist())

                return {
                    "[Content_Types].xml",
                    "word/document.xml",
                }.issubset(names)

        except zipfile.BadZipFile:
            return False

    return False

def store_file(payload):
    digest = calculate_hash(payload)

    directory = settings.DOWNLOAD_DIR / "objects"
    directory.mkdir(parents=True, exist_ok=True)

    destination = directory / digest

    if not destination.exists():
        temp_path = None

        try:
            with tempfile.NamedTemporaryFile(
                dir=directory,
                delete=False,
            ) as temporary:
                temp_path = Path(temporary.name)
                temporary.write(payload)

            os.replace(temp_path, destination)

        finally:
            if temp_path and temp_path.exists():
                temp_path.unlink()

    relative_path = destination.relative_to(
        settings.DOWNLOAD_DIR
    ).as_posix()

    record, created = StoredFile.objects.get_or_create(
        sha256=digest,
        defaults={
            "path": relative_path,
            "size": len(payload),
        },
    )

    return record, created