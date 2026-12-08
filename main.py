import imaplib
import ssl
import re

from email import policy
from email.parser import BytesParser
from pathlib import Path
from getpass import getpass

IMAP_SERVER = "imap.gmail.com"
IMAP_PORT = 993
EMAIL_LIMIT = 10

BASE_DIR = Path(__file__).resolve().parent
DOWNLOAD_DIR = BASE_DIR / "downloads"

DOWNLOAD_DIR.mkdir(exist_ok=True)

def connect_gmail(email_address, app_password):
    mail = imaplib.IMAP4_SSL(
        IMAP_SERVER,
        IMAP_PORT,
        ssl_context=ssl.create_default_context(),
        timeout=30
    )

    try:
        mail.login(
            email_address,
            app_password.replace(" ", "")
        )
    except Exception:
        mail.shutdown()
        raise

    return mail

def get_email_ids(mail):
    status, _ = mail.select(
        "INBOX",
        readonly=True
    )

    if status != "OK":
        raise RuntimeError("Cannot open inbox.")

    status, data = mail.uid(
        "search",
        None,
        "ALL"
    )

    if status != "OK":
        raise RuntimeError("Email search failed.")

    return data[0].split()

def fetch_email(mail, email_id):
    status, data = mail.uid(
        "fetch",
        email_id,
        "(BODY.PEEK[])"
    )

    if status != "OK":
        return None

    for item in data:
        if isinstance(item, tuple):
            raw_email = item[1]

            return BytesParser(
                policy=policy.default
            ).parsebytes(raw_email)

    return None

def save_pdf_attachments(message, email_id):
    downloaded = 0

    for index, part in enumerate(message.walk()):

        filename = part.get_filename()

        if not filename:
            continue

        if not filename.lower().endswith(".pdf"):
            continue

        payload = part.get_payload(decode=True)

        if not payload:
            continue

        if not payload.startswith(b"%PDF-"):
            print(f"Skipped invalid PDF: {filename}")
            continue

        # Remove unsafe filename characters.
        safe_name = filename.replace("\\", "/")
        safe_name = safe_name.split("/")[-1]

        safe_name = re.sub(
            r"[^a-zA-Z0-9._-]",
            "_",
            safe_name
        )

        unique_name = (
            f"{email_id.decode()}_"
            f"{index}_{safe_name}"
        )

        file_path = DOWNLOAD_DIR / unique_name

        try:
            with open(file_path, "xb") as file:
                file.write(payload)

        except FileExistsError:
            print(f"Already exists: {unique_name}")
            continue

        downloaded += 1

        print(f"Downloaded: {unique_name}")

    return downloaded

def main():
    print("=" * 45)
    print("GMAIL PDF ATTACHMENT DOWNLOADER")
    print("=" * 45)

    email_address = input(
        "Enter Gmail address: "
    ).strip()

    app_password = getpass(
        "Enter App Password: "
    )

    total_downloaded = 0
    processed_emails = 0

    try:
        with connect_gmail(
            email_address,
            app_password
        ) as mail:

            print("\nGmail connected successfully!")

            email_ids = get_email_ids(mail)

            print(f"Total inbox emails: {len(email_ids)}")

            recent_emails = email_ids[-EMAIL_LIMIT:]

            print(f"Selected emails: {len(recent_emails)}")

            for email_id in reversed(recent_emails):

                message = fetch_email(mail, email_id)

                if message is None:
                    print(f"Could not fetch UID: {email_id}")
                    continue

                processed_emails += 1

                print("\n-----------------------------")
                print(f"Subject: {message['Subject']}")
                print(f"From: {message['From']}")

                count = save_pdf_attachments(
                    message,
                    email_id
                )

                total_downloaded += count

    except imaplib.IMAP4.error as error:
        print(f"IMAP error: {error}")

    except (OSError, RuntimeError) as error:
        print(f"Application error: {error}")

    finally:
        print("\n" + "=" * 45)
        print("PROCESSING SUMMARY")
        print(f"Emails processed: {processed_emails}")
        print(f"New PDFs downloaded: {total_downloaded}")
        print(f"Download folder: {DOWNLOAD_DIR}")
        print("=" * 45)

if __name__ == "__main__":
    main()
