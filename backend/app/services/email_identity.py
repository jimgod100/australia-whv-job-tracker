"""Derive literal recruitment identity without replacing the original observation."""

import re
from typing import Any

from app.models import ExternalApplicationEvent
from app.services.duplicates import normalize, normalize_title

CONFIRMATION_IDENTITY_RULE = "gmail_literal_confirmation_identity_v1"


def identifying_metadata(event: ExternalApplicationEvent) -> tuple[dict[str, Any], bool, bool]:
    metadata = dict(event.raw_metadata)
    if (
        event.provider != "gmail"
        or event.direction != "incoming"
        or re.match(r"^(?:re|fw|fwd)\s*:", event.subject, re.IGNORECASE)
    ):
        return metadata, False, False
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
