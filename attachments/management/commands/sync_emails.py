import logging
import imaplib

from pathlib import Path
from getpass import getpass

from django.core.management.base import (
    BaseCommand,
    CommandError,
)
from django.db import transaction

from attachments.models import (
    Email,
    Attachment,
    SyncState,
)

from attachments.services.email_client import (
    connect_gmail,
    select_inbox,
    search_new_emails,
    fetch_email,
)

from attachments.services.storage import (
    CONTENT_TYPES,
    sanitize_filename,
    is_valid_file,
    store_file,
)

logger = logging.getLogger("automation")

class Command(BaseCommand):
    help = "Synchronize Gmail attachments."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=100,
        )

    def handle(self, *args, **options):
        account = input("Gmail address: ").strip().lower()
        password = getpass("Gmail App Password: ")

        limit = options["limit"]

        if limit <= 0:
            raise CommandError("Limit must be positive.")

        processed = 0
        saved = 0
        reused = 0
        skipped = 0

        try:
            with connect_gmail(account, password) as mail:
                uid_validity = select_inbox(mail)

                state, _ = SyncState.objects.get_or_create(
                    account=account,
                    mailbox="INBOX",
                    uid_validity=uid_validity,
                )

                uids = search_new_emails(
                    mail,
                    state.last_uid,
                )[:limit]

                logger.info(
                    "New emails selected: %s",
                    len(uids),
                )

                for uid in uids:
                    message = fetch_email(mail, uid)

                    with transaction.atomic():
                        email_record, _ = (
                            Email.objects.get_or_create(
                                account=account,
                                mailbox="INBOX",
                                uid_validity=uid_validity,
                                uid=uid,
                                defaults={
                                    "subject": str(
                                        message.get("Subject", "")
                                    ),
                                    "sender": str(
                                        message.get("From", "")
                                    ),
                                    "received_at": str(
                                        message.get("Date", "")
                                    ),
                                },
                            )
                        )

                        for index, part in enumerate(
                            message.walk()
                        ):
                            if part.is_multipart():
                                continue

                            filename = part.get_filename()

                            if not filename:
                                continue

                            filename = sanitize_filename(
                                filename
                            )

                            extension = Path(
                                filename
                            ).suffix.lower()

                            if extension not in CONTENT_TYPES:
                                skipped += 1
                                continue

                            payload = part.get_payload(
                                decode=True
                            )

                            if not is_valid_file(
                                extension,
                                payload,
                            ):
                                skipped += 1

                                logger.warning(
                                    "Invalid attachment: UID %s",
                                    uid,
                                )
                                continue

                            stored_file, created = store_file(
                                payload
                            )

                            Attachment.objects.get_or_create(
                                email=email_record,
                                part_index=index,
                                defaults={
                                    "file": stored_file,
                                    "original_name": filename,
                                    "content_type": (
                                        CONTENT_TYPES[extension]
                                    ),
                                },
                            )

                            if created:
                                saved += 1
                            else:
                                reused += 1

                        state.last_uid = uid

                        state.save(
                            update_fields=["last_uid"]
                        )

                    processed += 1

                    logger.info(
                        "Successfully processed UID %s",
                        uid,
                    )

        except (imaplib.IMAP4.error, OSError, RuntimeError):
            logger.error(
                "Synchronization stopped after %s emails.",
                processed,
            )

            raise CommandError(
                "Synchronization failed. Check connection "
                "and credentials. Previously committed "
                "emails remain saved."
            )

        self.stdout.write(
            self.style.SUCCESS("Synchronization completed.")
        )

        self.stdout.write(f"Emails processed: {processed}")
        self.stdout.write(f"New files: {saved}")
        self.stdout.write(f"Reused files: {reused}")
        self.stdout.write(f"Skipped attachments: {skipped}")

        logger.info(
            "Sync completed: processed=%s saved=%s reused=%s",
            processed,
            saved,
            reused,
        )