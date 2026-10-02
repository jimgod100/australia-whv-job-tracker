"""Mailbox-aware presentation links; captured evidence remains unchanged."""

import re
from urllib.parse import urlencode

from fastapi import HTTPException

from app.models import ExternalApplicationEvent
from app.services.gmail_storage import GmailStorage


def message_url(identifier: str, address: str = "") -> str:
    if address:
        return f"https://mail.google.com/mail/?{urlencode({'authuser': address})}#all/{identifier}"
    return f"https://mail.google.com/mail/u/0/#all/{identifier}"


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
