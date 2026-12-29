"""Conservative suggestions, never canonical updates or legal assessments."""

import re
from email.utils import parseaddr

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DocumentVersion, ExternalApplicationEvent


def non_job_notification(event: ExternalApplicationEvent) -> bool:
    return (
        event.direction == "incoming"
        and parseaddr(event.sender or "")[1].rsplit("@", 1)[-1].casefold() == "homeaffairs.gov.au"
        and re.match(
            r"^IMMI Acknowledgement of Application Received\b", event.subject, re.IGNORECASE
        )
        is not None
    )


def propose(db: Session, event: ExternalApplicationEvent) -> None:
    if non_job_notification(event):
        event.source_type = "uncertain"
        event.proposed_status, event.proposed_fields = None, {}
        return
    text = f"{event.subject} {event.evidence_excerpt}".casefold()
    fields: dict[str, str] = {}
    status = None
    occurred = event.occurred_at.date().isoformat() if event.occurred_at else None
    if event.direction == "outgoing":
        reply = bool(re.match(r"^(?:re|fw|fwd)\s*:", event.subject, re.IGNORECASE))
        explicit_application = bool(
            re.search(
                r"(?:i am applying|please find (?:attached|my)|attached (?:my )?(?:resume|cv))",
                event.evidence_excerpt,
                re.IGNORECASE,
            )
        )
        if (not reply or explicit_application) and re.search(
            r"\b(application|applying|apply for|resume|cv|curriculum vitae)\b", text
        ):
            event.source_type = "sent_email"
            status = "Applied"
            fields["application_method"] = "Email"
            if occurred:
                fields["applied_at"] = occurred
            filenames = event.raw_metadata.get("attachment_filenames", [])
            for kind, field in (
                ("Resume", "resume_version"),
                ("Cover letter", "cover_letter_version"),
            ):
                versions = db.scalars(
                    select(DocumentVersion).where(DocumentVersion.kind == kind)
                ).all()
                matches = [version for version in versions if version.filename in filenames]
                if len(matches) == 1:
                    fields[field] = matches[0].name
    elif event.direction == "incoming":
        positive_invitation = not re.search(
            r"(?:cannot|can't|unable to|not able to|will not).{0,35}(?:offer|invite)", text
        )
        # Intent must be explicit; generic 'unfortunately' is insufficient.
        if re.search(
            r"(your application (?:was|has been|is) (?:unsuccessful|not successful)|not (?:be )?progressing (?:with )?your application|you (?:were|have been) not selected for (?:the|this) (?:role|position)|will not be proceeding with your application)",
            text,
        ):
            event.source_type, status = "rejection", "Rejected"
            if occurred:
                fields["rejection_date"] = occurred
        elif positive_invitation and re.search(
            r"(invite you (?:to|for) an interview|invitation to interview|interview invitation)",
            text,
        ):
            event.source_type, status = "interview_invitation", "Interview"
            # Only a labelled ISO date is parsed, never message date as interview date.
            match = re.search(r"interview date\s*:\s*(\d{4}-\d{2}-\d{2})\b", text)
            if match:
                from datetime import date

                try:
                    fields["interview_date"] = date.fromisoformat(match[1]).isoformat()
                except ValueError:
                    pass
        elif positive_invitation and re.search(
            r"(offer you the (?:role|position)|offer of employment)", text
        ):
            event.source_type, status = "offer", "Offer"
            if occurred:
                fields["offer_date"] = occurred
        elif re.search(
            r"(received your application|application (?:has been )?received|thank you for applying)",
            text,
        ):
            event.source_type, status = "application_confirmation", "Applied"
        elif re.search(
            r"please (?:send|provide|confirm).{0,60}(?:resume|cv|availability|application|right to work)",
            text,
        ):
            event.source_type = "request_for_information"
        elif re.search(r"(?:regarding|in relation to) your application", text):
            event.source_type = "employer_reply"
        elif event.source_type in {"employer_reply", "request_for_information"}:
            status = None
        else:
            event.source_type = "uncertain"
        if occurred and event.source_type != "uncertain":
            fields["response_date"] = occurred
    elif event.direction == "platform":
        visible = (event.raw_metadata.get("platform_status") or "").casefold().strip()
        if visible in {"applied", "application submitted", "applied on seek"} or (
            event.provider == "backpacker_jobboard"
            and visible == "sent"
            and event.raw_metadata.get("platform_application_id")
        ):
            event.source_type, status = "platform_application", "Applied"
            if occurred:
                fields["applied_at"] = occurred
            elif event.raw_metadata.get("application_date"):
                fields["applied_at"] = event.raw_metadata["application_date"]
        elif visible in {"application unsuccessful", "rejected", "unsuccessful"}:
            event.source_type, status = "rejection", "Rejected"
            if occurred:
                fields["rejection_date"] = occurred
        elif visible == "employer viewed":
            event.source_type = "platform_status"
        else:
            event.source_type = "uncertain"
    event.proposed_status = status
    event.proposed_fields = fields
