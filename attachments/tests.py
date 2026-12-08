import tempfile

from pathlib import Path
from unittest.mock import Mock

from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from .models import Email, Attachment, StoredFile

from .services.storage import (
    calculate_hash,
    is_valid_file,
    sanitize_filename,
    store_file,
)

from .services.email_client import search_new_emails

class StorageTests(TestCase):

    def test_same_content_same_hash(self):
        self.assertEqual(
            calculate_hash(b"hello"),
            calculate_hash(b"hello"),
        )

    def test_different_content_different_hash(self):
        self.assertNotEqual(
            calculate_hash(b"hello"),
            calculate_hash(b"world"),
        )

    def test_pdf_signature(self):
        self.assertTrue(
            is_valid_file(".pdf", b"%PDF-1.7")
        )

    def test_invalid_pdf(self):
        self.assertFalse(
            is_valid_file(".pdf", b"invalid")
        )

    def test_empty_file(self):
        self.assertFalse(
            is_valid_file(".pdf", b"")
        )

    def test_filename_sanitization(self):
        self.assertEqual(
            sanitize_filename("../../report.pdf"),
            "report.pdf",
        )

    def test_duplicate_storage(self):
        with tempfile.TemporaryDirectory() as directory:

            with override_settings(
                DOWNLOAD_DIR=Path(directory)
            ):
                first, first_created = store_file(
                    b"same content"
                )

                second, second_created = store_file(
                    b"same content"
                )

                self.assertTrue(first_created)
                self.assertFalse(second_created)
                self.assertEqual(first.id, second.id)

                self.assertEqual(
                    StoredFile.objects.count(),
                    1,
                )

                self.assertEqual(
                    len(list(
                        (Path(directory) / "objects").iterdir()
                    )),
                    1,
                )

class SynchronizationTests(TestCase):

    def test_old_uid_is_excluded(self):
        mail = Mock()

        mail.uid.return_value = (
            "OK",
            [b"105 106 108"],
        )

        self.assertEqual(
            search_new_emails(mail, 105),
            [106, 108],
        )

class DashboardTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="tester",
            password="test-password",
            is_staff=True,
        )

    def test_anonymous_access_redirects(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 302)

    def test_dashboard_loads(self):
        self.client.force_login(self.user)

        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)

    def test_missing_attachment(self):
        self.client.force_login(self.user)

        response = self.client.get("/download/999/")

        self.assertEqual(response.status_code, 404)

    def test_file_download(self):
        self.client.force_login(self.user)

        with tempfile.TemporaryDirectory() as directory:

            with override_settings(
                DOWNLOAD_DIR=Path(directory)
            ):
                payload = b"%PDF-1.7 example"

                stored, _ = store_file(payload)

                email = Email.objects.create(
                    account="test@example.com",
                    mailbox="INBOX",
                    uid_validity=1,
                    uid=101,
                )

                attachment = Attachment.objects.create(
                    email=email,
                    file=stored,
                    original_name="report.pdf",
                    content_type="application/pdf",
                    part_index=1,
                )

                response = self.client.get(
                    f"/download/{attachment.id}/"
                )

                self.assertEqual(
                    response.status_code,
                    200,
                )

                self.assertEqual(
                    b"".join(response.streaming_content),
                    payload,
                )

                response.close()

# Create your tests here.
