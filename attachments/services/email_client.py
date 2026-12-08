import imaplib
import ssl

from contextlib import contextmanager
from email import policy
from email.parser import BytesParser

@contextmanager
def connect_gmail(account, password):
    context = ssl.create_default_context()

    mail = imaplib.IMAP4_SSL(
        "imap.gmail.com",
        993,
        ssl_context=context,
        timeout=30,
    )

    try:
        mail.login(
            account,
            password.replace(" ", ""),
        )

        yield mail

    finally:
        try:
            mail.logout()
        except (imaplib.IMAP4.error, OSError):
            mail.shutdown()

def select_inbox(mail):
    status, _ = mail.select(
        "INBOX",
        readonly=True,
    )

    if status != "OK":
        raise RuntimeError("Cannot select inbox.")

    _, data = mail.response("UIDVALIDITY")

    if not data or not data[0]:
        raise RuntimeError("UIDVALIDITY unavailable.")

    return int(data[0])

def search_new_emails(mail, last_uid):
    status, data = mail.uid(
        "search",
        None,
        f"UID {last_uid + 1}:*",
    )

    if status != "OK":
        raise RuntimeError("Email search failed.")

    return sorted({
        int(uid)
        for uid in data[0].split()
        if int(uid) > last_uid
    })

def fetch_email(mail, uid):
    status, data = mail.uid(
        "fetch",
        str(uid),
        "(BODY.PEEK[])",
    )

    if status != "OK":
        raise RuntimeError("Email fetch failed.")

    for item in data:
        if isinstance(item, tuple):
            return BytesParser(
                policy=policy.default
            ).parsebytes(item[1])

    raise RuntimeError("Email data unavailable.")