from datetime import date

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.evidence_schemas import ApprovalDecision, ExternalEventInput
from app.models import Application, ApplicationEvent, ExternalApplicationEvent, Job, now
from app.schemas import ApplicationInput
from app.serialization import record
from app.services.email_identity import CONFIRMATION_IDENTITY_RULE, identifying_metadata
from app.services.evidence_matching import match_event
from app.services.evidence_proposals import propose
from app.services.gmail_links import display_url
from app.services.system_review import SystemApprovalDecision

APP_FIELDS = set(ApplicationInput.model_fields)
EVIDENCE_FIELDS = APP_FIELDS - {"status", "notes", "follow_up_date"}


def snapshot(application: Application) -> dict:
    return {
        key: value.isoformat() if isinstance(value, date) else value
        for key in APP_FIELDS
        if (value := getattr(application, key)) is not None
    }


def capture_snapshot(db: Session, event: ExternalApplicationEvent) -> None:
    app = (
        db.get(Application, event.matched_application_id) if event.matched_application_id else None
    )
    event.application_snapshot = snapshot(app) if app else {}


def stage_event(db: Session, data: ExternalEventInput) -> tuple[ExternalApplicationEvent, bool]:
    existing = db.scalar(
        select(ExternalApplicationEvent).where(
            ExternalApplicationEvent.provider == data.provider,
            ExternalApplicationEvent.provider_event_id == data.provider_event_id,
        )
    )
    if existing:
        # Evidence is immutable; changed upstream text does not rewrite the original.
        return existing, False
    event = ExternalApplicationEvent(**data.model_dump(mode="python"))
    event.raw_metadata = data.raw_metadata.model_dump(mode="json")
    propose(db, event)
    match_event(db, event)
    capture_snapshot(db, event)
    try:
        with db.begin_nested():
            db.add(event)
            db.flush()
    except IntegrityError:
        existing = db.scalar(
            select(ExternalApplicationEvent).where(
                ExternalApplicationEvent.provider == data.provider,
                ExternalApplicationEvent.provider_event_id == data.provider_event_id,
            )
        )
        if existing is None:
            raise
        return existing, False
    return event, True


def require_event(
    db: Session, event_id: str, revision: int | None = None
) -> ExternalApplicationEvent:
    event = db.scalar(
        select(ExternalApplicationEvent)
        .where(ExternalApplicationEvent.id == event_id)
        .with_for_update()
    )
    if not event:
        raise HTTPException(404, "Evidence not found")
    if revision is not None and revision != event.revision:
        raise HTTPException(409, "Evidence changed; refresh before reviewing")
    return event


def require_reviewable(event: ExternalApplicationEvent) -> None:
    if event.review_status in {"approved", "dismissed"}:
        raise HTTPException(409, "Evidence already reviewed")


def match_manually(db: Session, event: ExternalApplicationEvent, job_id: str) -> None:
    require_reviewable(event)
    job = db.get(Job, job_id)
    if not job or job.archived or job.merged_into_id:
        raise HTTPException(422, "Choose an active surviving job")
    event.matched_job_id = job.id
    event.matched_application_id = job.application.id
    event.match_confidence = "Manual"
    event.match_reasons = ["Job explicitly selected; source evidence retained"]
    event.review_status = "needs_review" if event.source_type == "uncertain" else "pending"
    capture_snapshot(db, event)
    event.revision += 1


def approve_event(
    db: Session,
    event: ExternalApplicationEvent,
    decision: ApprovalDecision | SystemApprovalDecision,
) -> None:
    require_reviewable(event)
    if not event.matched_application_id:
        raise HTTPException(422, "Match a job before approving")
    job = db.get(Job, event.matched_job_id)
    if not job or job.archived or job.merged_into_id:
        raise HTTPException(409, "Matched job is archived or merged; review the match")
    app = db.scalar(
        select(Application).where(Application.id == event.matched_application_id).with_for_update()
    )
    if app is None:
        raise HTTPException(409, "Matched application is unavailable")
    if snapshot(app) != event.application_snapshot:
        raise HTTPException(
            409, "Application changed since matching; match again to refresh the review"
        )
    if set(decision.fields) - EVIDENCE_FIELDS:
        raise HTTPException(
            422, "Only application dates, method and document metadata may be approved"
        )
    current = {key: getattr(app, key) for key in APP_FIELDS}
    validated = ApplicationInput.model_validate(
        {**current, **decision.fields, "status": decision.status}
    )
    changes = {}
    for key, value in validated.model_dump().items():
        previous = getattr(app, key)
        if previous != value:
            changes[key] = {
                "from": previous.isoformat() if isinstance(previous, date) else previous,
                "to": value.isoformat() if isinstance(value, date) else value,
            }
            setattr(app, key, value)
    # No today-based date inference. Review date and historical occurrence are separate.
    reviewed = now()
    changes["external_evidence"] = {
        "id": event.id,
        "provider": event.provider,
        "provider_event_id": event.provider_event_id,
        "provider_thread_id": event.provider_thread_id,
        "occurred_at": event.occurred_at.isoformat() if event.occurred_at else None,
        "captured_at": event.captured_at.isoformat(),
        "reviewed_at": reviewed.isoformat(),
        "source_application_date": event.raw_metadata.get("application_date"),
        "historical_backfill": bool(
            event.occurred_at and event.occurred_at.date() < app.created_at.date()
        )
        or any(
            isinstance(getattr(validated, field), date)
            and getattr(validated, field) < app.created_at.date()
            for field in decision.fields
        ),
        "review_actor": decision.review_actor,
        "review_note": decision.review_note,
        "description": (
            "External evidence automatically approved by a deterministic system rule."
            if decision.review_actor == "system"
            else "External evidence approved by delegated agent under explicit user authorization."
            if decision.review_actor == "delegated_agent"
            else "External evidence approved by user."
        ),
    }
    if isinstance(decision, SystemApprovalDecision):
        event.automation_rule = decision.automation_rule
        event.automation_version = decision.automation_version
        changes["external_evidence"]["automation_rule"] = decision.automation_rule
        changes["external_evidence"]["automation_version"] = decision.automation_version
        identity, literal_confirmation, _ = identifying_metadata(event)
        if literal_confirmation:
            changes["external_evidence"].update(
                identity_rule=CONFIRMATION_IDENTITY_RULE,
                identified_company=identity["company"],
                identified_title=identity["title"],
            )
    history = ApplicationEvent(application_id=app.id, status=app.status, changes=changes)
    db.add(history)
    db.flush()
    event.review_status = "approved"
    event.reviewed_at = reviewed
    event.review_actor = decision.review_actor
    event.review_note = decision.review_note
    event.resulting_application_event_id = history.id
    event.revision += 1


def batch_safe(db: Session, event: ExternalApplicationEvent) -> bool:
    if (
        event.match_confidence != "High"
        or event.review_status != "pending"
        or not event.proposed_status
    ):
        return False
    app = (
        db.get(Application, event.matched_application_id) if event.matched_application_id else None
    )
    if not app or snapshot(app) != event.application_snapshot:
        return False
    transitions = {
        "Applied": {"Not reviewed", "Interested", "Preparing", "Applied"},
        "Interview": {"Applied", "Follow-up", "Interview"},
        "Rejected": {"Applied", "Follow-up", "Interview", "Rejected"},
        "Offer": {"Applied", "Follow-up", "Interview", "Offer"},
    }
    if app.status not in transitions.get(event.proposed_status, set()):
        return False
    for field, value in event.proposed_fields.items():
        current = getattr(app, field)
        normalized = current.isoformat() if isinstance(current, date) else current
        if current is not None and normalized != value:
            return False
    return True


def event_record(db: Session, event: ExternalApplicationEvent) -> dict:
    job = db.get(Job, event.matched_job_id) if event.matched_job_id else None
    history = (
        db.get(ApplicationEvent, event.resulting_application_event_id)
        if event.resulting_application_event_id
        else None
    )
    return {
        **record(event),
        "review_actor": event.review_actor
        or ("legacy_unknown" if event.review_status == "approved" else None),
        "resolved_source_url": display_url(event),
        "batch_approvable": batch_safe(db, event),
        "approved_status": history.status if history else None,
        "job": {
            "id": job.id,
            "title": job.title,
            "company": job.company,
            "current_status": job.application.status,
        }
        if job
        else None,
    }
