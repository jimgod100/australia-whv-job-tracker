from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field, model_validator
from sqlalchemy import select

from app.evidence_api import DB
from app.models import now
from app.schemas import InputModel
from app.serialization import record
from app.services.sync_scheduler import SyncProvider, ensure_sources
from app.sync_models import SyncRun, SyncSourceState, SyncWorkerHeartbeat

router = APIRouter(prefix="/sync", tags=["Local application synchronization"])


class SourceUpdate(InputModel):
    enabled: bool


class RunRequest(InputModel):
    since: date | None = None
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
    source.enabled = data.enabled
    source.auth_status = "unknown" if data.enabled else "disabled"
    if data.enabled:
        source.requires_reauthentication = (
            False  # Permit one real session check, never assume connected.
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
    if data.since and provider != "gmail":
        raise HTTPException(
            422, "Platform history uses its accessible records; date ranges apply to Gmail"
        )
    existing = db.scalar(
        select(SyncRun).where(
            SyncRun.provider == provider, SyncRun.status.in_(["queued", "running"])
        )
    )
    if existing:
        if existing.since != data.since:
            raise HTTPException(
                409, "Finish the active provider run before changing its historical range"
            )
        return record(existing)
    run = SyncRun(
        provider=provider,
        kind="historical" if data.since else "manual",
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
