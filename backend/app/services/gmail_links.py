"""Mailbox-aware presentation links; captured evidence remains unchanged."""

import hashlib
import re
from urllib.parse import parse_qs, urlencode, urlsplit

from fastapi import HTTPException

from app.models import ExternalApplicationEvent
from app.services.gmail_storage import GmailStorage


def message_url(identifier: str, address: str = "") -> str:
    if address:
        return f"https://mail.google.com/mail/?{urlencode({'authuser': address})}#all/{identifier}"
    return f"https://mail.google.com/mail/u/0/#all/{identifier}"


def equivalent_message_links(first: str | None, second: str | None, provider_event_id: str) -> bool:
    """Only equivalent generated Gmail locators in the same mailbox namespace.

    Legacy numeric browser-account links have no explicit mailbox selector. An
    explicit authuser must hash to the event's verified mailbox identity. Other
    observation fields must still match exactly in the caller.
    """
    account, separator, identifier = provider_event_id.partition(":")
    if (
        not separator
        or not re.fullmatch(r"[a-f0-9]{20}", account)
        or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", identifier)
    ):
        return False
    for url in (first, second):
        if not url:
            return False
        try:
            parts = urlsplit(url)
            if (
                parts.scheme != "https"
                or parts.hostname != "mail.google.com"
                or parts.username is not None
                or parts.password is not None
                or parts.port not in (None, 443)
                or not re.fullmatch(r"/mail/(?:u/\d+/)?", parts.path)
                or parts.fragment != f"all/{identifier}"
            ):
                return False
            query = parse_qs(parts.query, keep_blank_values=True, strict_parsing=True)
            if set(query) - {"authuser"}:
                return False
            if "authuser" in query:
                if len(query["authuser"]) != 1:
                    return False
                selected = hashlib.sha256(query["authuser"][0].casefold().encode()).hexdigest()[:20]
                if selected != account:
                    return False
        except ValueError:
            return False
    return True


def display_url(event: ExternalApplicationEvent) -> str | None:
    if event.provider != "gmail":
        return event.source_url
    try:
        value = GmailStorage().load()
    except HTTPException:
        return event.source_url
    account, separator, identifier = event.provider_event_id.partition(":")
    address = value.get("account_email", "")
    if (
        separator
        and account == value.get("account")
        and address
        and re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", identifier)
    ):
        return message_url(identifier, address)
    return event.source_url
