"""Restart-safe local scheduler. Provider failures never escape into the web application."""

import argparse
import logging
import signal
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import ExternalApplicationEvent, now
from app.services.historical_reconciliation import reconcile_history, remember_observation
from app.services.sync_auth_manager import AuthBrowserManager
from app.services.sync_reconciliation import reconcile_verified_event
from app.services.sync_scheduler import (
    SyncFailure,
    claim_due,
    ensure_sources,
    fail_run,
    finish_page,
    utc,
)
from app.sync_connectors.base import ProviderPage
from app.sync_models import SyncRun, SyncRunEvidence, SyncWorkerHeartbeat

Collector = Callable[[Session, SyncRun], ProviderPage]
LOG = logging.getLogger(__name__)


def collect(db: Session, run: SyncRun) -> ProviderPage:
    if run.provider == "gmail":
        from app.sync_connectors.gmail import collect_page

        return collect_page(db, run)
    from app.sync_connectors.platform import collect_page as platform_page

    return platform_page(db, run)


def process_page(
    db: Session, run: SyncRun, page: ProviderPage, *, captured_at: datetime | None = None
) -> dict[str, int]:
    """Shared verified-page reconciliation for both owned and ordinary browsers."""
    if len(page.events) > 100 or any(event.provider != run.provider for event in page.events):
        raise SyncFailure("parsing_failure")
    counts = {"seen": len(page.events), **page.extra_counts}
    for event in sorted(
        page.events,
        key=lambda item: (
            item.occurred_at.isoformat()
            if item.occurred_at
            else str(item.raw_metadata.application_date or "9999"),
            item.provider_event_id,
        ),
    ):
        if run.kind == "historical":
            result = remember_observation(db, run.id, event, captured_at=captured_at)
            for key, value in result.items():
                counts[key] = counts.get(key, 0) + value
            continue
        result = reconcile_verified_event(db, event, captured_at=captured_at)
        staged = db.scalar(
            select(ExternalApplicationEvent).where(
                ExternalApplicationEvent.provider == event.provider,
                ExternalApplicationEvent.provider_event_id == event.provider_event_id,
            )
        )
        assert staged is not None
        if db.get(SyncRunEvidence, (run.id, staged.id)) is None:
            db.add(
                SyncRunEvidence(
                    run_id=run.id,
                    external_event_id=staged.id,
                    job_created=bool(result["jobs_created"]),
                    auto_approved=bool(result["auto_approved"]),
                    lifecycle_linked=bool(result["linked"]),
                    connector_verified=True,
                )
            )
        for key, value in result.items():
            counts[key] = counts.get(key, 0) + value
    if run.kind == "historical" and page.cursor is None:
        db.flush()
        for key, value in reconcile_history(db, run.id).items():
            counts[key] = counts.get(key, 0) + value
    return counts


def tick(db: Session, owner: str, collector: Collector = collect) -> bool:
    ensure_sources(db)
    heartbeat = db.get(SyncWorkerHeartbeat, owner)
    if heartbeat is None:
        db.add(SyncWorkerHeartbeat(id=owner))
    else:
        heartbeat.updated_at = now()
    db.commit()
    claimed = claim_due(db, owner, now())
    if claimed is None:
        return False
    source, run = claimed
    provider, identifier = source.provider, run.id
    try:
        page = collector(db, run)
        counts = process_page(db, run, page)
        finish_page(db, provider, identifier, owner, now(), counts, page.cursor)
    except Exception as error:
        code = error.code if isinstance(error, SyncFailure) else "unexpected_error"
        fail_run(db, provider, identifier, owner, now(), code)
        LOG.warning("Provider %s stopped (%s)", provider, code)
    return True


def healthy(db: Session) -> bool:
    last = db.scalar(select(SyncWorkerHeartbeat).order_by(SyncWorkerHeartbeat.updated_at.desc()))
    return bool(last and now() - utc(last.updated_at) < timedelta(minutes=10))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Local read-only application-history synchronization"
    )
    parser.add_argument("--healthcheck", action="store_true")
    parser.add_argument("--once", action="store_true")
    options = parser.parse_args()
    # HTTP client's INFO requests contain private message IDs and query terms.
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    with SessionLocal() as db:
        if options.healthcheck:
            raise SystemExit(0 if healthy(db) else 1)
    owner = str(uuid4())
    manager = AuthBrowserManager()
    stopping = False

    def stop(_signal: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True

    previous_handler = signal.signal(signal.SIGTERM, stop)
    try:
        while not stopping:
            with SessionLocal() as db:
                if not options.once:
                    manager.pump(db)
                worked = tick(db, owner)
            if options.once:
                break
            if not worked and not stopping:
                time.sleep(10)
    finally:
        try:
            manager.close()
        finally:
            signal.signal(signal.SIGTERM, previous_handler)


if __name__ == "__main__":
    main()
