from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.evidence_schemas import (
    ApprovalDecision,
    BatchApproval,
    EventBatch,
    MatchDecision,
    Provider,
    ReviewDecision,
    ReviewStatus,
    SourceType,
)
from app.models import ExternalApplicationEvent, ImportBatch, ImportItem, Job, now
from app.serialization import application_record, record
from app.services.application_evidence import (
    approve_event,
    batch_safe,
    event_record,
    match_manually,
    require_event,
    require_reviewable,
    stage_event,
)

router = APIRouter(tags=["Application evidence"])
DB = Annotated[Session, Depends(get_db)]


@router.post("/activity/import", status_code=201)
def import_events(data: EventBatch, db: DB) -> dict:
    results = [stage_event(db, event) for event in data.events]
    db.commit()
    return {
        "items": [event_record(db, event) for event, _ in results],
        "created": sum(created for _, created in results),
    }


@router.get("/activity")
def inbox(
    db: DB,
    review_status: ReviewStatus | None = None,
    provider: Provider | None = None,
    source_type: SourceType | None = None,
    direction: str | None = Query(None, pattern="^(incoming|outgoing|platform|recommendation)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    query = select(ExternalApplicationEvent)
    if review_status:
        query = query.where(ExternalApplicationEvent.review_status == review_status)
    if provider:
        query = query.where(ExternalApplicationEvent.provider == provider)
    if source_type:
        query = query.where(ExternalApplicationEvent.source_type == source_type)
    if direction:
        query = query.where(ExternalApplicationEvent.direction == direction)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(ExternalApplicationEvent.created_at.desc(), ExternalApplicationEvent.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [event_record(db, event) for event in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/activity/recommendations")
def recommendations(db: DB) -> dict:
    query = (
        select(ImportBatch.id, ImportBatch.created_at, func.count(ImportItem.id))
        .join(ImportItem, ImportItem.batch_id == ImportBatch.id)
        .where(ImportBatch.format == "recommendations", ImportItem.status == "pending")
        .group_by(ImportBatch.id, ImportBatch.created_at)
        .order_by(ImportBatch.created_at.desc())
        .limit(20)
    )
    return {
        "items": [
            {"id": batch_id, "created_at": captured, "pending": count}
            for batch_id, captured, count in db.execute(query)
        ]
    }


@router.post("/activity/{event_id}/match")
def match(event_id: str, data: MatchDecision, db: DB) -> dict:
    event = require_event(db, event_id, data.revision)
    match_manually(db, event, data.job_id)
    db.commit()
    return event_record(db, event)


@router.post("/activity/{event_id}/approve")
def approve(event_id: str, data: ApprovalDecision, db: DB) -> dict:
    event = require_event(db, event_id, data.revision)
    approve_event(db, event, data)
    db.commit()
    return event_record(db, event)


@router.post("/activity/{event_id}/dismiss")
def dismiss(event_id: str, data: ReviewDecision, db: DB) -> dict:
    event = require_event(db, event_id, data.revision)
    require_reviewable(event)
    event.review_status, event.reviewed_at = "dismissed", now()
    event.revision += 1
    db.commit()
    return event_record(db, event)


@router.post("/activity/{event_id}/draft")
def create_draft(event_id: str, data: ReviewDecision, db: DB) -> dict:
    event = require_event(db, event_id, data.revision)
    require_reviewable(event)
    if event.draft_import_batch_id:
        return {"batch_id": event.draft_import_batch_id}
    original = f"Provider: {event.provider}\nEvent ID: {event.provider_event_id}\nSubject: {event.subject}\nExcerpt: {event.evidence_excerpt}"
    fields = {
        key: event.raw_metadata[key]
        for key in ("title", "company", "location", "external_job_id")
        if event.raw_metadata.get(key)
    }
    fields.update(
        {"source": event.provider, "source_url": event.source_url, "raw_advertisement": original}
    )
    batch = ImportBatch(format="text", original=original)
    db.add(batch)
    db.flush()
    db.add(
        ImportItem(
            batch_id=batch.id,
            position=0,
            original=original,
            extracted=fields,
            warnings=[
                "External application evidence is not a job advertisement; verify all missing job facts."
            ],
        )
    )
    event.draft_import_batch_id = batch.id
    event.revision += 1
    db.commit()
    return {"batch_id": batch.id}


@router.post("/activity/approve-batch")
def approve_batch(data: BatchApproval, db: DB) -> dict:
    events = []
    for event_id, decision in sorted(data.decisions.items()):
        event = require_event(db, event_id, decision.revision)
        if not batch_safe(db, event):
            raise HTTPException(
                422, "Batch approval requires high-confidence, unambiguous proposals"
            )
        if decision.status != event.proposed_status or decision.fields != event.proposed_fields:
            raise HTTPException(
                422, "Batch approval must explicitly confirm the displayed proposal"
            )
        approve_event(db, event, decision)
        events.append(event)
    db.commit()
    return {"items": [event_record(db, event) for event in events]}


@router.get("/jobs/{job_id}/timeline")
def timeline(job_id: str, db: DB) -> dict:
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    events = db.scalars(
        select(ExternalApplicationEvent)
        .where(ExternalApplicationEvent.matched_job_id == job_id)
        .order_by(ExternalApplicationEvent.occurred_at, ExternalApplicationEvent.created_at)
    ).all()
    return {
        "application": application_record(job.application),
        "discovery": {"date": job.date_discovered, "source": job.source},
        "sources": [record(source) for source in job.sources],
        "external_events": [event_record(db, event) for event in events],
    }
