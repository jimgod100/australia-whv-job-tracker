import logging
import signal
from unittest.mock import Mock

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import sync_worker
from app.models import ExternalApplicationEvent, Job
from app.services.sync_scheduler import SyncFailure
from app.sync_connectors.base import ProviderPage
from app.sync_models import SyncRun, SyncSourceState
from app.sync_worker import healthy, tick
from tests.test_sync_reconciliation import observation
from tests.test_sync_scheduler import enabled


def test_sigterm_closes_authentication_helper_and_restores_handler(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys

    handlers = []
    manager = Mock()
    monkeypatch.setattr(sys, "argv", ["sync-worker"])
    monkeypatch.setattr(sync_worker, "SessionLocal", lambda: session)
    monkeypatch.setattr(sync_worker, "AuthBrowserManager", lambda: manager)

    def register(kind, handler):
        handlers.append((kind, handler))
        return signal.SIG_DFL

    def interrupted_tick(_db: Session, _owner: str) -> bool:
        assert handlers[0][0] == signal.SIGTERM
        handlers[0][1](signal.SIGTERM, None)
        return False

    monkeypatch.setattr(sync_worker.signal, "signal", register)
    monkeypatch.setattr(sync_worker, "tick", interrupted_tick)
    sync_worker.main()
    manager.pump.assert_called_once_with(session)
    manager.close.assert_called_once_with()
    assert handlers[-1] == (signal.SIGTERM, signal.SIG_DFL)


def test_disabled_worker_heartbeat_without_provider_calls(session: Session) -> None:
    def forbidden(_db: Session, _run: SyncRun) -> ProviderPage:
        pytest.fail("Disabled providers must not access network")

    assert tick(session, "worker", forbidden) is False
    assert healthy(session) is True
    assert session.scalars(select(SyncRun)).all() == []


def test_worker_entrypoint_suppresses_private_http_request_logs(
    session: Session, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    import sys

    monkeypatch.setattr(sys, "argv", ["sync-worker", "--once"])
    monkeypatch.setattr(sync_worker, "SessionLocal", lambda: session)
    for name in ("httpx", "httpcore"):
        monkeypatch.setattr(logging.getLogger(name), "level", logging.NOTSET)

    def network_tick(_db: Session, _owner: str) -> bool:
        logging.getLogger("httpx").info("GET /messages/fixture-private-id?q=private-title")
        logging.getLogger("httpcore").debug("fixture-private-header")
        sync_worker.LOG.warning("Provider gmail stopped (unavailable)")
        return True

    monkeypatch.setattr(sync_worker, "tick", network_tick)
    with caplog.at_level(logging.DEBUG):
        sync_worker.main()
    assert "fixture-private" not in caplog.text and "private-title" not in caplog.text
    assert "Provider gmail stopped (unavailable)" in caplog.text


def test_worker_stages_then_reconciles_and_finishes_run(session: Session) -> None:
    enabled(session)
    assert tick(session, "worker", lambda _db, _run: ProviderPage(events=[observation()]))
    run = session.scalar(select(SyncRun))
    assert run.status == "completed"
    assert run.counts["auto_approved"] == 1 and run.counts["jobs_created"] == 1
    assert session.scalar(select(ExternalApplicationEvent)).review_actor == "system"
    assert healthy(session)


def test_malformed_provider_page_is_atomic(session: Session) -> None:
    enabled(session)

    def mixed(_db: Session, _run: SyncRun) -> ProviderPage:
        return ProviderPage(events=[observation(), observation(provider="seek")])

    tick(session, "worker", mixed)
    assert session.scalars(select(Job)).all() == []
    assert session.scalars(select(ExternalApplicationEvent)).all() == []
    assert session.get(SyncSourceState, "gmail").last_error_code == "parsing_failure"


def test_provider_failure_isolated_and_logs_sanitized(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    enabled(session)
    enabled(session, "seek")

    def collector(_db: Session, run: SyncRun) -> ProviderPage:
        if run.provider == "gmail":
            raise RuntimeError("fixture-private-mailbox@example.test fixture-private-token")
        return ProviderPage()

    with caplog.at_level(logging.WARNING):
        tick(session, "worker", collector)
        tick(session, "worker", collector)
    assert "fixture-private" not in caplog.text
    assert session.get(SyncSourceState, "gmail").last_error_code == "unexpected_error"
    assert session.get(SyncSourceState, "seek").auth_status == "connected"


def test_platform_auth_failure_is_visible_and_stops_retries(session: Session) -> None:
    enabled(session, "seek")

    def expired(_db: Session, _run: SyncRun) -> ProviderPage:
        raise SyncFailure("session_expired")

    tick(session, "worker", expired)
    source = session.get(SyncSourceState, "seek")
    assert source.auth_status == "expired" and source.requires_reauthentication
    assert tick(session, "worker", expired) is False
