"""Leased ordinary-Chrome collection through the local native host, never public HTTP."""

import hashlib
import json
import sys
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import Field, TypeAdapter, model_validator
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.browser_bridge import HISTORY_URLS, MAX_BYTES, BrowserCapture
from app.config import settings
from app.database import SessionLocal
from app.models import now
from app.schemas import InputModel
from app.services.sync_scheduler import (
    SyncFailure,
    claim_due,
    ensure_sources,
    fail_run,
    finish_page,
    utc,
)
from app.sync_connectors.base import ProviderPage
from app.sync_models import AUTH_ACTIVE, SyncAuthSession, SyncRun, SyncSourceState
from app.sync_worker import process_page


class BrowserLeaseError(ValueError):
    """The extension may reacquire work without discarding its saved observations."""


Board = Literal["seek", "indeed", "backpacker_jobboard"]


class Configure(InputModel):
    operation: Literal["configure_browser"]
    provider: Board
    enabled: bool


class Poll(InputModel):
    operation: Literal["poll_browser"]
    providers: list[Board] = Field(min_length=1, max_length=3)

    @model_validator(mode="after")
    def unique_providers(self) -> "Poll":
        if len(set(self.providers)) != len(self.providers):
            raise ValueError("Repeated provider")
        return self


class WorkIdentity(InputModel):
    provider: Board
    run_id: UUID
    owner: UUID


class Batch(WorkIdentity):
    operation: Literal["browser_batch"]
    capture: BrowserCapture
    sequence: int = Field(ge=1, le=20)
    final: bool
    limit_reached: bool = False


class Failure(WorkIdentity):
    operation: Literal["browser_failure"]
    code: Literal[
        "login_required",
        "session_expired",
        "captcha",
        "provider_blocked",
        "markup_changed",
        "network_unavailable",
        "unavailable",
        "parsing_failure",
    ]


Request = Annotated[Configure | Poll | Batch | Failure, Field(discriminator="operation")]
REQUEST: TypeAdapter[Configure | Poll | Batch | Failure] = TypeAdapter(Request)


def source_for(db: Session, provider: str) -> SyncSourceState:
    source = db.scalar(
        select(SyncSourceState).where(SyncSourceState.provider == provider).with_for_update()
    )
    assert source is not None
    return source


def configure(db: Session, request: Configure) -> dict:
    source = source_for(db, request.provider)
    active = db.scalar(
        select(SyncAuthSession.id).where(
            SyncAuthSession.provider == request.provider,
            SyncAuthSession.status.in_(AUTH_ACTIVE),
            SyncAuthSession.expires_at > now(),
        )
    )
    if request.enabled and (
        active or (source.lease_expires_at and utc(source.lease_expires_at) > now())
    ):
        raise ValueError("Finish active provider work before changing collectors")
    if not request.enabled and source.collector != "ordinary_chrome":
        return {"ok": True}  # Never disable the separate owned browser from this UI.
    if source.collector != "ordinary_chrome" or request.enabled:
        # Explicit reconnection retires old board runs without deleting their evidence.
        for run in db.scalars(
            select(SyncRun).where(
                SyncRun.provider == source.provider,
                SyncRun.status.in_(["running", "queued", "failed"]),
            )
        ):
            run.status, run.finished_at = "cancelled", now()
        source.collector = "ordinary_chrome"
    if request.enabled:
        db.add(SyncRun(provider=source.provider, kind="historical", cursor={"max_records": 500}))
    source.enabled = request.enabled
    source.auth_status = "unknown" if request.enabled else "disabled"
    source.requires_reauthentication = False
    source.last_error_code = source.last_error_message = None
    source.next_run_at = now() if request.enabled else None
    source.lease_owner = source.lease_expires_at = None
    source.collector_last_seen_at = now()
    db.commit()
    return {"ok": True}


def poll(db: Session, request: Poll) -> dict:
    for source in db.scalars(
        select(SyncSourceState).where(
            SyncSourceState.provider.in_(request.providers),
            SyncSourceState.collector == "ordinary_chrome",
        )
    ):
        source.collector_last_seen_at = now()
    db.commit()
    claimed = claim_due(
        db, str(uuid4()), now(), collector="ordinary_chrome", providers=list(request.providers)
    )
    if claimed is None:
        return {"ok": True, "work": None}
    source, run = claimed
    return {
        "ok": True,
        "work": {
            "provider": source.provider,
            "run_id": run.id,
            "owner": source.lease_owner,
            "page_url": HISTORY_URLS[source.provider],
            "sequence": run.cursor.get("sequence", 0) + 1,
        },
    }


def leased_run(db: Session, request: WorkIdentity) -> tuple[SyncSourceState, SyncRun]:
    source = source_for(db, request.provider)
    run = db.get(SyncRun, str(request.run_id))
    if (
        not source.enabled
        or source.collector != "ordinary_chrome"
        or source.lease_owner != str(request.owner)
        or source.requires_reauthentication
        or source.lease_expires_at is None
        or utc(source.lease_expires_at) <= now()
        or run is None
        or run.provider != source.provider
        or run.status != "running"
    ):
        raise BrowserLeaseError("No active matching browser lease")
    return source, run


def batch(db: Session, request: Batch) -> dict:
    capture = request.capture
    if capture.provider != request.provider:
        raise ValueError("Mismatched provider")
    run = db.get(SyncRun, str(request.run_id))
    digest = hashlib.sha256(request.model_dump_json().encode()).hexdigest()
    if (
        run
        and run.provider == request.provider
        and run.cursor.get("capture_id") == str(capture.capture_id)
    ):
        if run.cursor.get("sha256") != digest:
            raise ValueError("Reused batch identity")
        return {"ok": True, "counts": {}, "replayed": True}
    source, run = leased_run(db, request)
    if (
        run.started_at is None
        or request.sequence != run.cursor.get("sequence", 0) + 1
        or utc(capture.captured_at) < utc(run.started_at)
    ):
        raise ValueError("Stale or out-of-order browser batch")
    if request.sequence == 20 and not request.final:
        raise ValueError("Final batch required at the run ceiling")
    counts = process_page(
        db,
        run,
        ProviderPage(
            events=capture.events, cursor=None if request.final else {"browser_batch_pending": True}
        ),
        captured_at=capture.captured_at,
    )
    counts["limit_reached"] = int(request.limit_reached)
    audit = {
        "collector": "ordinary_chrome",
        "sequence": request.sequence,
        "capture_id": str(capture.capture_id),
        "sha256": digest,
        "captured_at": capture.captured_at.isoformat(),
        "page_url": capture.page_url,
    }
    finish_page(
        db,
        source.provider,
        run.id,
        str(request.owner),
        now(),
        counts,
        None if request.final else audit,
        audit=audit,
        retain_lease=not request.final,
    )
    return {"ok": True, "counts": counts, "replayed": False}


def dispatch(db: Session, value: object) -> dict:
    if settings.deployment_mode != "local":
        raise ValueError("Browser synchronization is local only")
    request = REQUEST.validate_python(value)
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(824726190)"))
    ensure_sources(db)
    if isinstance(request, Configure):
        return configure(db, request)
    if isinstance(request, Poll):
        return poll(db, request)
    if isinstance(request, Batch):
        return batch(db, request)
    source, run = leased_run(db, request)
    fail_run(db, source.provider, run.id, str(request.owner), now(), request.code)
    return {"ok": True}


def main() -> None:
    try:
        content = sys.stdin.buffer.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise ValueError("Browser message exceeds the size limit")
        with SessionLocal() as db:
            result = dispatch(db, json.loads(content))
    except BrowserLeaseError:
        print(json.dumps({"ok": False, "code": "lease_expired"}))
        return
    except (ValueError, SQLAlchemyError, SyncFailure):
        print(json.dumps({"ok": False, "error": "Browser synchronization rejected or unavailable"}))
        raise SystemExit(1) from None
    print(json.dumps(result))


if __name__ == "__main__":
    main()
