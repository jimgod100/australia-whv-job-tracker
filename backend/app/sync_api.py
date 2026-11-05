from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field, model_validator
from sqlalchemy import select

from app.evidence_api import DB
from app.models import ExternalApplicationEvent, now
from app.schemas import InputModel
from app.serialization import record
from app.services.sync_scheduler import SyncProvider, ensure_sources, utc
from app.sync_models import (
    AUTH_ACTIVE,
    SyncAuthSession,
    SyncRun,
    SyncRunEvidence,
    SyncSourceState,
    SyncWorkerHeartbeat,
)

router = APIRouter(prefix="/sync", tags=["Local application synchronization"])


class SourceUpdate(InputModel):
    enabled: bool
    collector: Literal["owned_browser", "ordinary_chrome"] | None = None


class RunRequest(InputModel):
    since: date | None = None
    historical: bool = False
    max_records: int = Field(default=500, ge=1, le=2000)

    @model_validator(mode="after")
    def bounded_history(self) -> "RunRequest":
        if self.since and not date.today() - timedelta(days=3650) <= self.since <= date.today():
            raise ValueError("Historical start must be within the past ten years")
        return self


def source_record(source: SyncSourceState) -> dict:
    return {
        key: value
        for key, value in record(source).items()
        if key not in {"lease_owner", "lease_expires_at"}
    }


@router.get("/sources")
def sources(db: DB) -> dict:
    ensure_sources(db)
    db.commit()
    heartbeat = db.scalar(
        select(SyncWorkerHeartbeat).order_by(SyncWorkerHeartbeat.updated_at.desc())
    )
    return {
        "items": [
            source_record(source)
            for source in db.scalars(select(SyncSourceState).order_by(SyncSourceState.provider))
        ],
        "worker_last_heartbeat": heartbeat.updated_at.isoformat() if heartbeat else None,
    }


@router.patch("/sources/{provider}")
def configure_source(provider: SyncProvider, data: SourceUpdate, db: DB) -> dict:
    ensure_sources(db)
    source = db.get(SyncSourceState, provider)
    assert source is not None
    if data.collector and data.collector != source.collector:
        if provider == "gmail" or (
            source.lease_expires_at and utc(source.lease_expires_at) > now()
        ):
            raise HTTPException(409, "Collector cannot change while this provider is active")
        active = db.scalar(
            select(SyncAuthSession.id).where(
                SyncAuthSession.provider == provider,
                SyncAuthSession.status.in_(AUTH_ACTIVE),
                SyncAuthSession.expires_at > now(),
            )
        )
        if active:
            raise HTTPException(409, "Close the authentication session before changing collectors")
        for run in db.scalars(
            select(SyncRun).where(
                SyncRun.provider == provider, SyncRun.status.in_(["running", "queued", "failed"])
            )
        ):
            run.status, run.finished_at = "cancelled", now()
        source.collector = data.collector
        source.collector_last_seen_at = None
        source.lease_owner = source.lease_expires_at = None
    if not data.enabled and source.collector == "ordinary_chrome":
        source.lease_owner = source.lease_expires_at = None
    source.enabled = data.enabled
    source.auth_status = "unknown" if data.enabled else "disabled"
    if data.enabled:
        source.requires_reauthentication = (
            db.scalar(
                select(SyncAuthSession.id)
                .where(
                    SyncAuthSession.provider == provider,
                    SyncAuthSession.status.in_(AUTH_ACTIVE),
                    SyncAuthSession.expires_at > now(),
                )
                .limit(1)
            )
            is not None
        )
        source.next_run_at = now()
    db.commit()
    return source_record(source)


@router.post("/sources/{provider}/run", status_code=202)
def request_run(provider: SyncProvider, data: RunRequest, db: DB) -> dict:
    ensure_sources(db)
    source = db.scalar(
        select(SyncSourceState).where(SyncSourceState.provider == provider).with_for_update()
    )
    assert source is not None
    if not source.enabled:
        raise HTTPException(409, "Enable this provider before requesting synchronization")
    if source.requires_reauthentication:
        raise HTTPException(409, "Reconnect this provider before requesting synchronization")
    if data.since and provider != "gmail":
        raise HTTPException(
            422, "Platform history uses its accessible records; date ranges apply to Gmail"
        )
    existing = db.scalar(
        select(SyncRun)
        .where(SyncRun.provider == provider, SyncRun.status.in_(["queued", "running", "failed"]))
        .order_by(SyncRun.created_at.desc(), SyncRun.id.desc())
        .limit(1)
    )
    if existing:
        historical = bool(data.since or data.historical)
        if (data.since or data.historical) and (
            existing.since != data.since
            or historical != (existing.kind == "historical")
            or existing.cursor.get("max_records", 500) != data.max_records
        ):
            raise HTTPException(
                409, "Finish the active provider run before changing its historical range"
            )
        # Sync now resumes the existing scope, budget and committed cursor.
        # A transient failure must not strand history behind a new manual run.
        if existing.status == "failed":
            existing.status = "queued"
            existing.finished_at = None
        source.next_run_at = now()
        db.commit()
        db.refresh(existing)
        return record(existing)
    run = SyncRun(
        provider=provider,
        kind="historical" if data.since or data.historical else "manual",
        since=data.since,
        cursor={"max_records": data.max_records},
    )
    db.add(run)
    source.next_run_at = now()
    db.commit()
    db.refresh(run)
    return record(run)


@router.get("/runs")
def runs(
    db: DB, provider: SyncProvider | None = None, limit: int = Query(20, ge=1, le=100)
) -> dict:
    query = select(SyncRun).order_by(SyncRun.created_at.desc(), SyncRun.id.desc()).limit(limit)
    if provider:
        query = query.where(SyncRun.provider == provider)
    return {"items": [record(run) for run in db.scalars(query)]}


@router.get("/reconciliation-summary")
def historical_summary(db: DB) -> dict:
    latest: dict[str, SyncRun] = {}
    for run in db.scalars(
        select(SyncRun)
        .where(SyncRun.kind == "historical")
        .order_by(SyncRun.created_at.desc(), SyncRun.id.desc())
    ):
        latest.setdefault(run.provider, run)
    evidence = db.execute(
        select(SyncRunEvidence, ExternalApplicationEvent)
        .join(
            ExternalApplicationEvent,
            ExternalApplicationEvent.id == SyncRunEvidence.external_event_id,
        )
        .where(SyncRunEvidence.run_id.in_([run.id for run in latest.values()]))
    ).all()
    jobs = {event.matched_job_id for _, event in evidence if event.matched_job_id}
    created = {
        event.matched_job_id
        for link, event in evidence
        if link.job_created and event.matched_job_id
    }
    return {
        "providers": [reconciliation_report(run.id, db) for run in latest.values()],
        "unique_applications": len(jobs),
        "matched_existing_jobs": len(jobs - created),
        "jobs_created": len(created),
        "needs_review": len(
            {event.id for _, event in evidence if event.review_status == "needs_review"}
        ),
        "needs_match": len(
            {event.id for _, event in evidence if event.review_status == "needs_match"}
        ),
    }


@router.get("/runs/{run_id}/report")
def reconciliation_report(run_id: str, db: DB) -> dict:
    run = db.get(SyncRun, run_id)
    if run is None:
        raise HTTPException(404, "Synchronization run not found")
    records = db.execute(
        select(SyncRunEvidence, ExternalApplicationEvent)
        .join(
            ExternalApplicationEvent,
            ExternalApplicationEvent.id == SyncRunEvidence.external_event_id,
        )
        .where(SyncRunEvidence.run_id == run_id)
    ).all()
    jobs = {event.matched_job_id for _, event in records if event.matched_job_id}
    created_jobs = {event.matched_job_id for link, event in records if link.job_created}
    return {
        "run": record(run),
        "provider": run.provider,
        "unique_evidence": len(records),
        "unique_applications": len(jobs),
        "matched_existing_jobs": len(jobs - created_jobs),
        "jobs_created": len(created_jobs),
        "auto_approved": sum(link.auto_approved for link, _ in records),
        "lifecycle_linked": sum(link.lifecycle_linked for link, _ in records),
        "needs_review": sum(event.review_status == "needs_review" for _, event in records),
        "needs_match": sum(event.review_status == "needs_match" for _, event in records),
        "duplicates_skipped": run.counts.get("duplicates", 0),
        "limit_reached": bool(run.counts.get("limit_reached", 0)),
    }
