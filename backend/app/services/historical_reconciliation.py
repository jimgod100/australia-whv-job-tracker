"""Stage bounded history first, then reconcile explicit occurrences chronologically."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.evidence_schemas import ExternalEventInput
from app.models import ExternalApplicationEvent
from app.services.application_evidence import stage_event
from app.services.sync_reconciliation import (
    occurrence_date,
    reconcile_verified_event,
    same_observation,
)
from app.services.sync_scheduler import utc
from app.sync_models import SyncRunEvidence


def remember_observation(
    db: Session, run_id: str, data: ExternalEventInput, *, captured_at: datetime | None = None
) -> dict[str, int]:
    event, created = stage_event(db, data)
    if created and captured_at is not None:
        event.captured_at = captured_at
    link = db.get(SyncRunEvidence, (run_id, event.id))
    if link is None:
        link = SyncRunEvidence(
            run_id=run_id,
            external_event_id=event.id,
            connector_verified=same_observation(event, data),
        )
        db.add(link)
    if not link.connector_verified and event.review_status not in {"approved", "dismissed"}:
        event.review_status = "needs_review"
        event.match_reasons = [
            *event.match_reasons,
            "Stored evidence differs from verified connector observation",
        ]
    return {"created": int(created), "duplicates": int(not created)}


def ordering(event: ExternalApplicationEvent) -> tuple[datetime, str]:
    if event.occurred_at:
        occurrence = utc(event.occurred_at)
    elif (explicit_date := occurrence_date(event)) is not None:
        occurrence = datetime.combine(explicit_date, datetime.min.time(), tzinfo=UTC)
    else:
        occurrence = datetime.max.replace(tzinfo=UTC)
    return occurrence, event.provider_event_id


def reconcile_history(db: Session, run_id: str) -> dict[str, int]:
    rows = db.execute(
        select(SyncRunEvidence, ExternalApplicationEvent)
        .join(
            ExternalApplicationEvent,
            ExternalApplicationEvent.id == SyncRunEvidence.external_event_id,
        )
        .where(SyncRunEvidence.run_id == run_id, SyncRunEvidence.connector_verified.is_(True))
    ).all()
    counts: dict[str, int] = {}
    for link, event in sorted(rows, key=lambda row: ordering(row[1])):
        values = {field: getattr(event, field) for field in ExternalEventInput.model_fields}
        if values["occurred_at"]:
            values["occurred_at"] = utc(values["occurred_at"])
        result = reconcile_verified_event(db, ExternalEventInput.model_validate(values))
        link.job_created = link.job_created or bool(result["jobs_created"])
        link.auto_approved = link.auto_approved or bool(result["auto_approved"])
        link.lifecycle_linked = link.lifecycle_linked or bool(result["linked"])
        for key, value in result.items():
            if key not in {"created", "duplicates"}:
                counts[key] = counts.get(key, 0) + value
    return counts
