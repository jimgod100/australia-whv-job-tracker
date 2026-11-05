"""Durable provider leases and bounded retry scheduling. No network calls or credentials."""

from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import or_, select, update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.config import settings
from app.sync_models import SyncRun, SyncSourceState

SyncProvider = Literal["gmail", "seek", "indeed", "backpacker_jobboard"]
PROVIDERS: tuple[SyncProvider, ...] = ("gmail", "seek", "indeed", "backpacker_jobboard")
LEASE_MINUTES = 10
ERRORS = {
    "login_required": "Sign in interactively in the local synchronization browser.",
    "session_expired": "The saved provider session expired; sign in again.",
    "captcha": "The provider requires an interactive security check; automation stopped.",
    "provider_blocked": "The provider blocked this browser. Automatic retries stopped; restore permitted account access before reconnecting.",
    "markup_changed": "Application-history structure changed; no guessed records were imported.",
    "network_unavailable": "Provider could not be reached; retry is scheduled with backoff.",
    "rate_limited": "Provider rate limit reached; retry is scheduled with backoff.",
    "unavailable": "This provider connector is unavailable in the current runtime.",
    "provider_busy": "Another operation owns the provider session; retry later.",
    "parsing_failure": "A provider record failed validation; no partial page was approved.",
    "unexpected_error": "Synchronization failed; private exception details were not logged.",
    "authentication_interrupted": "The local authentication browser closed or restarted. Start a new connection.",
}


class SyncFailure(Exception):
    def __init__(self, code: str) -> None:
        self.code = code if code in ERRORS else "unexpected_error"
        super().__init__(ERRORS[self.code])


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def interval(provider: str) -> timedelta:
    name = "backpacker" if provider == "backpacker_jobboard" else provider
    return timedelta(minutes=getattr(settings, f"sync_{name}_interval_minutes"))


def ensure_sources(db: Session) -> None:
    for provider in PROVIDERS:
        if db.get(SyncSourceState, provider) is None:
            name = "backpacker" if provider == "backpacker_jobboard" else provider
            enabled = bool(getattr(settings, f"sync_{name}_enabled"))
            insert = (
                postgres_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
            )
            db.execute(
                insert(SyncSourceState)
                .values(
                    provider=provider,
                    enabled=enabled,
                    auth_status="unknown" if enabled else "disabled",
                )
                .on_conflict_do_nothing(index_elements=["provider"])
            )
    db.flush()


def claim_due(
    db: Session,
    owner: str,
    clock: datetime,
    *,
    collector: str = "owned_browser",
    providers: list[str] | None = None,
) -> tuple[SyncSourceState, SyncRun] | None:
    """An expired lease resumes its durable running run instead of losing its cursor."""
    clock = utc(clock)
    sources = db.scalars(
        select(SyncSourceState)
        .where(
            SyncSourceState.collector == collector,
            SyncSourceState.provider.in_(providers if providers is not None else PROVIDERS),
            SyncSourceState.enabled.is_(True),
            SyncSourceState.requires_reauthentication.is_(False),
            or_(SyncSourceState.next_run_at.is_(None), SyncSourceState.next_run_at <= clock),
            or_(
                SyncSourceState.lease_expires_at.is_(None),
                SyncSourceState.lease_expires_at <= clock,
            ),
        )
        .order_by(SyncSourceState.next_run_at.asc().nulls_first(), SyncSourceState.provider)
    ).all()
    for source in sources:
        acquired = db.execute(
            update(SyncSourceState)
            .execution_options(synchronize_session="fetch")
            .where(
                SyncSourceState.provider == source.provider,
                SyncSourceState.collector == collector,
                SyncSourceState.enabled.is_(True),
                SyncSourceState.requires_reauthentication.is_(False),
                or_(
                    SyncSourceState.lease_expires_at.is_(None),
                    SyncSourceState.lease_expires_at <= clock,
                ),
            )
            .values(
                lease_owner=owner,
                lease_expires_at=clock + timedelta(minutes=LEASE_MINUTES),
                last_attempt_at=clock,
            )
        )
        if acquired.rowcount != 1:  # type: ignore[attr-defined]
            continue
        run = db.scalar(
            select(SyncRun)
            .where(SyncRun.provider == source.provider, SyncRun.status.in_(["running", "queued"]))
            .order_by(SyncRun.created_at, SyncRun.id)
            .with_for_update()
        )
        if run is None:
            run = db.scalar(
                select(SyncRun)
                .where(SyncRun.provider == source.provider, SyncRun.status == "failed")
                .order_by(SyncRun.created_at.desc(), SyncRun.id.desc())
            )
            if run is None:
                run = SyncRun(provider=source.provider)
                db.add(run)
        run.status = "running"
        run.finished_at = None
        run.error_code = run.error_message = None
        run.started_at = run.started_at or clock
        db.flush()
        db.commit()
        return source, run
    db.commit()
    return None


def finish_page(
    db: Session,
    provider: str,
    run_id: str,
    owner: str,
    clock: datetime,
    counts: dict[str, int],
    cursor: dict | None,
    *,
    audit: dict | None = None,
    retain_lease: bool = False,
) -> None:
    source = db.scalar(
        select(SyncSourceState).where(SyncSourceState.provider == provider).with_for_update()
    )
    if source is None or source.lease_owner != owner:
        raise SyncFailure("provider_busy")
    run = db.get(SyncRun, run_id)
    assert run is not None
    run.counts = {key: run.counts.get(key, 0) + value for key, value in counts.items()} | {
        key: value for key, value in run.counts.items() if key not in counts
    }
    run.cursor = cursor or audit or {}
    source.records_seen = run.counts.get("seen", 0)
    source.records_created = run.counts.get("created", 0)
    source.records_updated = run.counts.get("auto_approved", 0) + run.counts.get("linked", 0)
    source.auth_status = "connected" if source.enabled else "disabled"
    source.last_error_code = source.last_error_message = None
    source.consecutive_failures = 0
    source.requires_reauthentication = False
    if cursor:
        source.next_run_at = utc(clock) + timedelta(seconds=30)
    else:
        run.status = "completed"
        run.finished_at = utc(clock)
        source.last_success_at = utc(clock)
        source.next_run_at = utc(clock) + interval(provider)
    if retain_lease:
        source.lease_expires_at = utc(clock) + timedelta(minutes=LEASE_MINUTES)
    else:
        source.lease_owner = source.lease_expires_at = None
    db.commit()


def fail_run(
    db: Session, provider: str, run_id: str, owner: str, clock: datetime, code: str
) -> None:
    db.rollback()
    source = db.scalar(
        select(SyncSourceState).where(SyncSourceState.provider == provider).with_for_update()
    )
    if source is None or source.lease_owner != owner:
        return
    code = code if code in ERRORS else "unexpected_error"
    source.last_error_code, source.last_error_message = code, ERRORS[code]
    source.consecutive_failures += 1
    source.requires_reauthentication = code in {
        "login_required",
        "session_expired",
        "captcha",
        "provider_blocked",
    }
    source.auth_status = (
        "expired"
        if code == "session_expired"
        else ("login_required" if source.requires_reauthentication else "unavailable")
    )
    source.next_run_at = utc(clock) + min(
        interval(provider) * 2 ** min(source.consecutive_failures, 6), timedelta(hours=24)
    )
    source.lease_owner = source.lease_expires_at = None
    run = db.get(SyncRun, run_id)
    assert run is not None
    run.status = "failed"
    run.error_code, run.error_message = code, ERRORS[code]
    run.finished_at = utc(clock)
    db.commit()
