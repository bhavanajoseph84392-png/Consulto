import email
import imaplib
import os
from datetime import datetime, timedelta, timezone

IMAP_HOST = "imap.gmail.com"


def fetch_replies_from(addresses: set[str], since_days: int = 7) -> list[dict]:
    """Return headers of mail received from the given addresses in the last N days.

    Opens the INBOX read-only, so messages are not marked as read.
    """
    sender = os.environ["GMAIL_ADDRESS"]
    password = os.environ["GMAIL_APP_PASSWORD"]
    since = (datetime.now(timezone.utc) - timedelta(days=since_days)).strftime("%d-%b-%Y")

    replies = []
    with imaplib.IMAP4_SSL(IMAP_HOST) as imap:
        imap.login(sender, password)
        imap.select("INBOX", readonly=True)

        for addr in addresses:
            status, data = imap.search(None, f'(FROM "{addr}" SINCE {since})')
            if status != "OK":
                continue

            for num in data[0].split():
                status, msg_data = imap.fetch(num, "(RFC822.HEADER)")
                if status != "OK":
                    continue

                msg = email.message_from_bytes(msg_data[0][1])
                replies.append({
                    "from_email": addr,
                    "message_id": msg.get("Message-ID"),
                    "subject": msg.get("Subject", ""),
                    "date_header": msg.get("Date"),
                })
    return replies