"""Derive literal recruitment identity without replacing the original observation."""

import re
from email.utils import parseaddr
from typing import Any

from app.models import ExternalApplicationEvent
from app.services.duplicates import normalize, normalize_title

CONFIRMATION_IDENTITY_RULE = "gmail_literal_confirmation_identity_v1"
BOARD_CONFIRMATION_RULE = "gmail_backpacker_confirmation_identity_v1"


def board_confirmation_identity(event: ExternalApplicationEvent) -> dict[str, str] | None:
    """Read an exact board receipt; the employer is deliberately not inferred."""
    if event.provider != "gmail" or event.direction != "incoming":
        return None
    address = parseaddr(event.sender or "")[1].casefold()
    if address.rsplit("@", 1)[-1] != "backpackerjobboard.com.au":
        return None
    subject = re.fullmatch(
        r"Thank you for your application \(Job ID#([1-9]\d{0,11})\)", event.subject, re.IGNORECASE
    )
    if subject is None:
        return None
    text = re.sub(r"\s+", " ", re.sub(r"[\u200b-\u200d\ufeff]", "", event.evidence_excerpt)).strip()
    if len(re.findall(r"\bThank you for your application for\b", text, re.IGNORECASE)) != 1:
        return None
    receipt = re.match(
        r"^Your application has been received\. Backpacker Job Board(?: NZ)? Hey [^.!?]{1,100}? "
        r"Thank you for your application for ([^.!?]{1,250})\. This has been sent through to the employer(?:\s|$)",
        text,
        re.IGNORECASE,
    )
    if receipt is None:
        return None
    return {
        "title": receipt.group(1).strip(),
        "external_job_id": subject.group(1),
        "external_job_provider": "backpacker_jobboard",
        "identity_rule": BOARD_CONFIRMATION_RULE,
    }


def identifying_metadata(event: ExternalApplicationEvent) -> tuple[dict[str, Any], bool, bool]:
    metadata = dict(event.raw_metadata)
    if (
        event.provider != "gmail"
        or event.direction != "incoming"
        or re.match(r"^(?:re|fw|fwd)\s*:", event.subject, re.IGNORECASE)
    ):
        return metadata, False, False
    board = board_confirmation_identity(event)
    if board:
        for field, normalizer in (("title", normalize_title), ("external_job_id", str)):
            if metadata.get(field) and normalizer(metadata[field]) != normalizer(board[field]):
                return metadata, False, True
        return {**metadata, **board}, False, False
    text = re.sub(r"[\u200b-\u200d\ufeff]", "", event.evidence_excerpt)
    # A complete, delimited confirmation sentence; not a guess from an address,
    # a truncated snippet, generic receipt, recommendation or application draft.
    matches = list(
        re.finditer(
            r"\bThank you for applying for the position of ([^.;!?]{1,250}?) with ([^.;!?]{1,200}?)\.(?=\s|$)",
            text,
            re.IGNORECASE,
        )
    )
    if len(matches) != 1:
        return metadata, False, bool(matches)
    found = matches[0]
    prefix = text[: found.start()].strip()
    if prefix and not re.fullmatch(r"(?:Hi|Dear|Hello)\s+[^.;!?]{1,100},", prefix, re.IGNORECASE):
        return metadata, False, False
    title, company = (part.strip() for part in found.groups())
    if re.search(r"\bwith\b", company, re.IGNORECASE):
        return metadata, False, False
    if not title or not company:
        return metadata, False, False
    for field, value, normalizer in (
        ("company", company, normalize),
        ("title", title, normalize_title),
    ):
        if metadata.get(field) and normalizer(metadata[field]) != normalizer(value):
            return dict(event.raw_metadata), False, True
        metadata[field] = value
    return metadata, True, False


def identity_provenance(event: ExternalApplicationEvent) -> dict[str, Any]:
    metadata, literal_confirmation, conflict = identifying_metadata(event)
    if conflict:
        return {}
    if metadata.get("identity_rule") == BOARD_CONFIRMATION_RULE:
        return {
            "identity_rule": BOARD_CONFIRMATION_RULE,
            "identified_title": metadata["title"],
            "advertised_job_provider": metadata["external_job_provider"],
            "advertised_job_id": metadata["external_job_id"],
        }
    if literal_confirmation:
        return {
            "identity_rule": CONFIRMATION_IDENTITY_RULE,
            "identified_company": metadata["company"],
            "identified_title": metadata["title"],
        }
    return {}
