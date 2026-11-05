"""Deterministic reconciliation for connector-verified evidence; no provider writes here."""

import re
from datetime import UTC, date, datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.evidence_schemas import EventMetadata, ExternalEventInput
from app.models import Application, ApplicationEvent, ExternalApplicationEvent, Job, now
from app.schemas import JobInput
from app.services.application_evidence import approve_event, capture_snapshot, stage_event
from app.services.duplicates import normalize, normalize_title
from app.services.email_identity import BOARD_CONFIRMATION_RULE, identifying_metadata
from app.services.evidence_matching import match_event
from app.services.evidence_proposals import non_job_notification, propose
from app.services.gmail_links import equivalent_message_links
from app.services.jobs import create_job
from app.services.system_review import SystemApprovalDecision

SAFE_FROM = {
    "Applied": {"Not reviewed", "Interested", "Preparing"},
    "Interview": {"Applied", "Follow-up"},
    "Rejected": {"Applied", "Follow-up", "Interview"},
    "Offer": {"Applied", "Follow-up", "Interview"},
}
DATE_FIELDS = {"Applied": "applied_at", "Rejected": "rejection_date", "Offer": "offer_date"}


def occurrence_date(event: ExternalApplicationEvent) -> date | None:
    """An application date can date Applied, never a later provider status."""
    if event.occurred_at:
        return event.occurred_at.date()
    if event.proposed_status == "Applied" and event.raw_metadata.get("application_date"):
        return date.fromisoformat(event.raw_metadata["application_date"])
    return None


def explicit_intent(event: ExternalApplicationEvent) -> bool:
    if non_job_notification(event):
        return False
    if event.direction == "platform":
        return event.source_type in {"platform_application", "rejection"} and bool(
            event.proposed_status
        )
    if event.direction == "incoming":
        return event.source_type in {
            "application_confirmation",
            "interview_invitation",
            "rejection",
            "offer",
        } and bool(event.proposed_status)
    if event.direction == "outgoing":
        if re.match(r"^(?:re|fw|fwd)\s*:", event.subject, re.IGNORECASE):
            return False
        return event.proposed_status == "Applied" and bool(
            re.search(
                r"\b(?:i am applying|i would like to apply|apply for the|application for)\b",
                f"{event.subject} {event.evidence_excerpt}",
                re.IGNORECASE,
            )
        )
    return False


def has_provider_identity(event: ExternalApplicationEvent) -> bool:
    if event.provider == "gmail":
        return bool(re.fullmatch(r"[a-f0-9]{20}:[a-zA-Z0-9_-]{1,100}", event.provider_event_id))
    return event.provider in {"seek", "indeed", "backpacker_jobboard", "company_site"} and bool(
        event.provider_event_id and event.direction == "platform"
    )


def verified_match(event: ExternalApplicationEvent, job: Job, *, created_job: bool) -> bool:
    metadata, _, identity_conflict = identifying_metadata(event)
    if identity_conflict:
        return False
    if event.match_confidence != "High" or len(event.candidate_job_ids) != 1:
        return False
    if metadata.get("company") and normalize(metadata["company"]) != normalize(job.company):
        return False
    if metadata.get("title") and normalize_title(metadata["title"]) != job.normalized_title:
        return False
    if created_job:
        return True  # No candidates and explicit complete metadata checked before creation.
    if event.provider == "gmail":
        if event.direction == "outgoing":
            return "Same thread as previously approved evidence" in event.match_reasons or (
                any(
                    reason in event.match_reasons
                    for reason in (
                        "Company exact normalized match",
                        "Company appears in subject",
                        "Employer email domain matches company website",
                    )
                )
                and any(
                    reason in event.match_reasons
                    for reason in ("Title exact normalized match", "Job title appears in subject")
                )
            )
        return (
            (
                metadata.get("identity_rule") == BOARD_CONFIRMATION_RULE
                and event.source_type == "application_confirmation"
                and "Exact advertised job ID and title in a board confirmation"
                in event.match_reasons
            )
            or (
                "Literal application confirmation identifies company and title"
                in event.match_reasons
                and event.source_type == "application_confirmation"
            )
            or "Same thread as previously approved evidence" in event.match_reasons
            or (
                "Employer email domain matches company website" in event.match_reasons
                and any(
                    reason in event.match_reasons
                    for reason in ("Title exact normalized match", "Job title appears in subject")
                )
            )
        )
    external_id = event.raw_metadata.get("external_job_id")
    return bool(external_id) and any(
        source.external_job_id == external_id
        and source.source.casefold().replace(" ", "_") == event.provider
        for source in job.sources
    )


def conflict_reason(event: ExternalApplicationEvent, app: Application) -> str | None:
    status = event.proposed_status
    if not status:
        return "No explicit lifecycle transition"
    if app.status != status and app.status not in SAFE_FROM.get(status, set()):
        return "Incoming state conflicts with or regresses the canonical application"
    occurred = occurrence_date(event)
    if occurred is None:
        return "No exact occurrence date for chronological reconciliation"
    # Future interview dates are planned appointments, not a later completed transition.
    for field in ("applied_at", "rejection_date", "offer_date", "response_date"):
        current = getattr(app, field)
        if current and current > occurred:
            return "Evidence predates a later recorded application milestone"
    for field, proposed in event.proposed_fields.items():
        current = getattr(app, field)
        if field == "response_date" and current is not None:
            continue  # Preserve the first response date; a later reply is separate evidence.
        normalized = current.isoformat() if isinstance(current, date) else current
        if current is not None and normalized != proposed:
            return "Evidence conflicts with an existing application field"
    return None


def lifecycle_event(
    db: Session, event: ExternalApplicationEvent, app: Application
) -> ApplicationEvent | None:
    """Link only the same dated milestone; do not edit the prior immutable event."""
    date_field = DATE_FIELDS.get(app.status)
    event_date = occurrence_date(event)
    occurred = event_date.isoformat() if event_date else None
    canonical_date = (
        getattr(app, date_field).isoformat() if date_field and getattr(app, date_field) else None
    )
    for history in db.scalars(
        select(ApplicationEvent)
        .where(ApplicationEvent.application_id == app.id, ApplicationEvent.status == app.status)
        .order_by(ApplicationEvent.created_at.desc(), ApplicationEvent.id.desc())
    ):
        recorded = history.changes.get("external_evidence", {}).get("occurred_at")
        recorded_date = recorded[:10] if recorded else canonical_date
        if recorded_date and recorded_date == occurred:
            return history
    return None


def mark_approved(event: ExternalApplicationEvent, history: ApplicationEvent, rule: str) -> None:
    event.resulting_application_event_id = history.id
    event.review_status = "approved"
    event.review_actor = "system"
    event.review_note = f"Automatically reconciled by rule {rule}"
    event.automation_rule = rule
    event.automation_version = 1
    event.reviewed_at = now()
    event.revision += 1


def same_observation(event: ExternalApplicationEvent, data: ExternalEventInput) -> bool:
    """A verified scan cannot replace an immutable manual observation with the same ID."""
    if event.provider != data.provider or event.provider_event_id != data.provider_event_id:
        return False
    for field in (
        "subject",
        "direction",
        "raw_metadata",
        "evidence_excerpt",
        "source_url",
        "provider_thread_id",
        "occurred_at",
        "sender",
        "recipients",
    ):
        incoming = (
            data.raw_metadata.model_dump(mode="json")
            if field == "raw_metadata"
            else getattr(data, field)
        )
        stored = getattr(event, field)
        if field == "raw_metadata":
            stored = EventMetadata.model_validate(stored).model_dump(mode="json")
        if field == "occurred_at":
            stored = stored.replace(tzinfo=UTC) if stored and stored.tzinfo is None else stored
        if stored != incoming and not (
            field == "source_url"
            and event.provider == "gmail"
            and isinstance(stored, str)
            and isinstance(incoming, str)
            and equivalent_message_links(stored, incoming, event.provider_event_id)
        ):
            return False
    return True


def reconcile_verified_event(
    db: Session,
    data: ExternalEventInput,
    *,
    allow_job_creation: bool = True,
    captured_at: datetime | None = None,
) -> dict:
    """Caller must be a verified local connector, never the public import endpoint.

    Serializes reconciliation on PostgreSQL so simultaneous providers cannot create
    separate canonical transitions or duplicate jobs. The transaction owner commits.
    """
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(824726190)"))
    event, created = stage_event(db, data)
    db.refresh(event, with_for_update=True)
    if created and captured_at is not None:
        event.captured_at = captured_at
    result = {
        "created": int(created),
        "duplicates": int(not created),
        "jobs_created": 0,
        "auto_approved": 0,
        "linked": 0,
        "matched": 0,
        "needs_match": 0,
        "needs_review": 0,
    }
    if event.review_status in {"approved", "dismissed"}:
        return result
    if not created:
        event.revision += 1  # Invalidate an open review before refreshing its match/snapshot.
    # A manually staged identifier must not override a later connector's original evidence.
    if not same_observation(event, data):
        event.review_status = "needs_review"
        event.match_reasons = [
            *event.match_reasons,
            "Stored evidence differs from verified connector observation",
        ]
        result["needs_review"] = 1
        return result
    if non_job_notification(event):
        propose(db, event)  # Refresh derived fields only; original mail and history stay immutable.
    match_event(db, event)
    capture_snapshot(db, event)
    metadata, literal_confirmation, identity_conflict = identifying_metadata(event)
    if identity_conflict:
        result["needs_review"] = 1
        return result
    job_created = False
    if (
        allow_job_creation
        and not event.candidate_job_ids
        and event.proposed_status == "Applied"
        and has_provider_identity(event)
        and explicit_intent(event)
        and metadata.get("company")
        and metadata.get("title")
    ):
        create_job(
            db,
            JobInput(
                company=metadata["company"],
                title=metadata["title"],
                location=event.raw_metadata.get("location") or "Unknown",
                state="Unknown",
                country="Unknown",
                source=event.provider,
                source_url=event.source_url,
                external_job_id=event.raw_metadata.get("external_job_id"),
                description="Created from explicit application evidence; advertisement details unverified.",
                raw_advertisement=event.evidence_excerpt,
            ),
            commit=False,
            creation_evidence=event,
        )
        result["jobs_created"] = 1
        job_created = True
        match_event(db, event)
        capture_snapshot(db, event)
    job = db.get(Job, event.matched_job_id) if event.matched_job_id else None
    if not job:
        result["needs_match"] = 1
        return result
    app = db.scalar(
        select(Application).where(Application.id == job.application.id).with_for_update()
    )
    assert app is not None
    result["matched"] = 1
    reason = None
    if not has_provider_identity(event) or not explicit_intent(event):
        reason = "Provider identity or explicit application intent is insufficient for automation"
    elif not verified_match(event, job, created_job=job_created):
        reason = "Match lacks a unique deterministic provider identity"
    else:
        reason = conflict_reason(event, app)
    if reason:
        event.review_status = "needs_review"
        event.match_reasons = [*event.match_reasons, reason]
        result["needs_review"] = 1
        return result
    assert event.proposed_status is not None
    rule = f"{event.provider}_exact_{event.proposed_status.lower()}_v1"
    if literal_confirmation and event.proposed_status == "Applied":
        rule = "gmail_literal_confirmation_applied_v1"
    elif (
        metadata.get("identity_rule") == BOARD_CONFIRMATION_RULE
        and event.proposed_status == "Applied"
    ):
        rule = "gmail_board_confirmation_applied_v1"
    if app.status == event.proposed_status:
        existing = lifecycle_event(db, event, app)
        if existing:
            mark_approved(event, existing, f"{event.provider}_same_milestone_v1")
            result["linked"] = 1
        else:
            event.review_status = "needs_review"
            event.match_reasons = [
                *event.match_reasons,
                "Same state without a verifiable same-date canonical event",
            ]
            result["needs_review"] = 1
        return result
    capture_snapshot(db, event)
    fields = {
        key: value
        for key, value in event.proposed_fields.items()
        if key != "response_date" or app.response_date is None
    }
    approve_event(
        db,
        event,
        SystemApprovalDecision(
            revision=event.revision,
            status=event.proposed_status,
            fields=fields,
            automation_rule=rule,
            review_note=f"Automatically approved by rule {rule}",
        ),
    )
    result["auto_approved"] = 1
    return result
