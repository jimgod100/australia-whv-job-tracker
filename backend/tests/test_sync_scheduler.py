from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.services.sync_scheduler import claim_due, ensure_sources, fail_run, finish_page, utc
from app.sync_models import SyncRun, SyncSourceState

CLOCK = datetime(2026, 10, 2, 8, tzinfo=UTC)


def enabled(db: Session, provider: str = "gmail") -> SyncSourceState:
    ensure_sources(db)
    source = db.get(SyncSourceState, provider)
    assert source is not None
    source.enabled = True
    source.auth_status = "unknown"
    db.commit()
    return source


def test_disabled_providers_make_no_runs(session: Session) -> None:
    ensure_sources(session)
    assert claim_due(session, "worker", CLOCK) is None
    assert session.scalars(select(SyncRun)).all() == []


def test_due_schedule_records_success_and_next_run(session: Session) -> None:
    enabled(session)
    claimed = claim_due(session, "worker", CLOCK)
    assert claimed is not None
    source, run = claimed
    assert claim_due(session, "other", CLOCK) is None
    finish_page(
        session,
        source.provider,
        run.id,
        "worker",
        CLOCK,
        {"seen": 10, "created": 4, "auto_approved": 2, "linked": 1},
        None,
    )
    assert source.auth_status == "connected" and run.status == "completed"
    assert source.records_seen == 10 and source.records_created == 4 and source.records_updated == 3
    assert utc(source.last_attempt_at) == CLOCK and utc(source.last_success_at) == CLOCK
    assert utc(source.next_run_at) == CLOCK + timedelta(minutes=20)
    assert claim_due(session, "worker", CLOCK + timedelta(minutes=19)) is None


def test_crash_restart_resumes_same_run_and_cursor(session: Session) -> None:
    enabled(session)
    source, run = claim_due(session, "crashed-worker", CLOCK)
    run.cursor = {"page": 2, "max_records": 500}
    run.counts = {"seen": 10, "created": 4}
    session.commit()
    assert claim_due(session, "restarted-worker", CLOCK + timedelta(minutes=9)) is None
    resumed_source, resumed = claim_due(session, "restarted-worker", CLOCK + timedelta(minutes=11))
    assert resumed.id == run.id and resumed.cursor["page"] == 2 and resumed.counts["seen"] == 10
    assert resumed_source.lease_owner == "restarted-worker"


def test_failed_provider_does_not_prevent_other_provider_claim(session: Session) -> None:
    enabled(session)
    enabled(session, "seek")
    source, run = claim_due(session, "worker", CLOCK)
    fail_run(session, source.provider, run.id, "worker", CLOCK, "network_unavailable")
    other, _ = claim_due(session, "worker", CLOCK)
    assert other.provider != source.provider
    assert source.consecutive_failures == 1
    assert utc(source.next_run_at) > CLOCK + timedelta(minutes=20)


@pytest.mark.parametrize(
    "code", ["session_expired", "login_required", "captcha", "provider_blocked"]
)
def test_auth_failure_stops_automatic_retry_until_interactive_recovery(
    session: Session, code: str
) -> None:
    enabled(session)
    source, run = claim_due(session, "worker", CLOCK)
    fail_run(session, source.provider, run.id, "worker", CLOCK, code)
    assert source.requires_reauthentication is True
    assert claim_due(session, "worker", CLOCK + timedelta(days=2)) is None
    assert run.error_code == code


def test_retry_preserves_cursor_and_sanitizes_error_then_recovers(session: Session) -> None:
    enabled(session)
    source, run = claim_due(session, "worker", CLOCK)
    run.cursor = {"page": 2}
    session.commit()
    fail_run(
        session, source.provider, run.id, "worker", CLOCK, "private token value must not be stored"
    )
    assert source.last_error_code == "unexpected_error"
    assert "token" not in source.last_error_message
    _, retry = claim_due(session, "worker", CLOCK + timedelta(hours=1))
    assert retry.id == run.id and retry.cursor == {"page": 2}
    assert retry.status == "running" and retry.finished_at is None
    assert utc(retry.started_at) == CLOCK
    finish_page(
        session, source.provider, run.id, "worker", CLOCK + timedelta(hours=1), {"seen": 2}, None
    )
    assert source.consecutive_failures == 0 and source.last_error_message is None


def test_paged_progress_accumulates_before_success(session: Session) -> None:
    enabled(session)
    source, run = claim_due(session, "worker", CLOCK)
    finish_page(
        session, source.provider, run.id, "worker", CLOCK, {"seen": 10, "created": 3}, {"page": 2}
    )
    assert source.last_success_at is None and run.status == "running"
    assert claim_due(session, "worker", CLOCK + timedelta(seconds=20)) is None
    _, continuation = claim_due(session, "worker", CLOCK + timedelta(seconds=30))
    assert continuation.id == run.id
    finish_page(
        session,
        source.provider,
        run.id,
        "worker",
        CLOCK + timedelta(seconds=30),
        {"seen": 5, "created": 2},
        None,
    )
    assert source.records_seen == 15 and source.records_created == 5


def test_api_range_enable_and_no_duplicate_queued_runs(client: TestClient) -> None:
    sources = client.get("/sync/sources").json()["items"]
    assert len(sources) == 4 and all(not source["enabled"] for source in sources)
    assert all("lease_owner" not in source for source in sources)
    assert client.post("/sync/sources/gmail/run", json={}).status_code == 409
    assert client.patch("/sync/sources/gmail", json={"enabled": True}).status_code == 200
    body = {"since": (datetime.now(UTC).date() - timedelta(days=180)).isoformat()}
    one = client.post("/sync/sources/gmail/run", json=body)
    assert one.status_code == 202
    repeated = client.post("/sync/sources/gmail/run", json=body)
    assert repeated.json()["id"] == one.json()["id"]
    assert len(client.get("/sync/runs").json()["items"]) == 1
    assert client.post("/sync/sources/gmail/run", json={"since": "1900-01-01"}).status_code == 422
    assert client.patch("/sync/sources/unknown", json={"enabled": True}).status_code == 422
    assert client.post("/sync/sources/gmail/run", json={"max_records": 2001}).status_code == 422


def test_manual_retry_resumes_failed_history_without_losing_scope_or_progress(
    client: TestClient, session: Session
) -> None:
    client.patch("/sync/sources/gmail", json={"enabled": True})
    since = (datetime.now(UTC).date() - timedelta(days=180)).isoformat()
    created = client.post(
        "/sync/sources/gmail/run", json={"since": since, "historical": True, "max_records": 2000}
    ).json()
    run = session.get(SyncRun, created["id"])
    run.status = "failed"
    run.error_code = "network_unavailable"
    run.finished_at = CLOCK
    run.cursor = {"max_records": 2000, "seen_ids": ["fixture-message"], "query_index": 3}
    run.counts = {"seen": 10, "created": 10}
    source = session.get(SyncSourceState, "gmail")
    source.next_run_at = datetime.now(UTC) + timedelta(hours=1)
    session.commit()
    retry = client.post("/sync/sources/gmail/run", json={}).json()
    assert retry["id"] == created["id"] and retry["status"] == "queued"
    assert retry["since"] == since and retry["kind"] == "historical"
    assert retry["cursor"] == run.cursor and retry["counts"] == {"seen": 10, "created": 10}
    assert retry["finished_at"] is None
    assert len(client.get("/sync/runs").json()["items"]) == 1
    assert (
        client.post(
            "/sync/sources/gmail/run",
            json={"since": (datetime.now(UTC).date() - timedelta(days=90)).isoformat()},
        ).status_code
        == 409
    )
