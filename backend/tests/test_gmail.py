import time
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import settings
from app.models import now
from app.services import gmail_adapter
from app.services.gmail_storage import GmailStorage
from app.services.sync_scheduler import claim_due
from app.sync_models import SyncRun, SyncSourceState
from tests.test_api import job


def expired_gmail(session: Session) -> SyncSourceState:
    source = SyncSourceState(
        provider="gmail",
        enabled=True,
        auth_status="expired",
        requires_reauthentication=True,
        consecutive_failures=3,
        last_error_code="session_expired",
        last_error_message="The saved provider session expired; sign in again.",
        last_success_at=now() - timedelta(days=8),
        next_run_at=now() + timedelta(hours=4),
        records_seen=9,
        records_created=2,
        records_updated=1,
    )
    session.add(source)
    session.commit()
    return source


def complete_fixture_oauth(client: TestClient) -> httpx.Response:
    start = client.post("/gmail/oauth/start")
    state = parse_qs(urlsplit(start.json()["authorization_url"]).query)["state"][0]
    cookie = f"whv_gmail_oauth={client.cookies.get('whv_gmail_oauth')}"
    return client.post(
        "/gmail/oauth/callback",
        json={"code": "fixture-code", "state": state},
        headers={"Cookie": cookie},
    )


def test_saved_expired_tokens_are_not_reported_connected(
    client: TestClient, configured: GmailStorage, session: Session
) -> None:
    configured.save({"tokens": {"access_token": "fixture-expired"}})
    expired_gmail(session)
    result = client.get("/gmail/status")
    assert result.status_code == 200 and result.json()["connected"] is False
    assert "fixture-expired" not in result.text


@pytest.mark.parametrize(("enabled", "leased"), [(True, False), (False, False), (True, True)])
def test_successful_oauth_recovers_existing_schedule_without_changing_scope(
    client: TestClient,
    configured: GmailStorage,
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
    enabled: bool,
    leased: bool,
) -> None:
    def request(method: str, url: str, **kwargs: object) -> dict:
        if url.endswith("/profile"):
            return {"emailAddress": "fixture@example.test"}
        return {
            "access_token": "fixture-new-access",
            "refresh_token": "fixture-new-refresh",
            "expires_in": 3600,
            "scope": gmail_adapter.SCOPE,
        }

    monkeypatch.setattr(gmail_adapter, "google_request", request)
    source = expired_gmail(session)
    source.enabled = enabled
    if leased:
        source.lease_owner = "fixture-existing-owner"
        source.lease_expires_at = now() + timedelta(minutes=5)
    original_cursor = {
        "since": "2026-04-05",
        "until": "2026-10-02",
        "max_records": 500,
        "seen_ids": ["fixture-message"],
    }
    run = SyncRun(
        provider="gmail",
        kind="historical",
        status="failed",
        since=now().date() - timedelta(days=30),
        started_at=now() - timedelta(hours=1),
        counts={"seen": 9},
        cursor=original_cursor,
        error_code="session_expired",
    )
    session.add(run)
    session.commit()
    original_success = source.last_success_at
    original_lease = source.lease_expires_at
    original_run_id, original_since, original_start = run.id, run.since, run.started_at
    response = complete_fixture_oauth(client)
    assert response.status_code == 200 and response.json() == {"connected": True}
    session.refresh(source)
    session.refresh(run)
    assert source.requires_reauthentication is False
    assert source.enabled == enabled and source.auth_status == (
        "connected" if enabled else "disabled"
    )
    assert source.last_error_code is None and source.last_error_message is None
    assert source.consecutive_failures == 0
    assert source.last_success_at == original_success
    assert (source.records_seen, source.records_created, source.records_updated) == (9, 2, 1)
    assert source.lease_expires_at == original_lease
    assert source.lease_owner == ("fixture-existing-owner" if leased else None)
    assert run.status == "failed" and run.cursor == original_cursor and run.counts == {"seen": 9}
    assert client.get("/gmail/status").json()["connected"] is True
    claimed = claim_due(session, "fixture-new-worker", now())
    if enabled and not leased:
        assert claimed is not None
        resumed = claimed[1]
        assert resumed.id == original_run_id and resumed.since == original_since
        assert resumed.started_at == original_start and resumed.cursor == original_cursor
        assert resumed.counts == {"seen": 9}
    else:
        assert claimed is None


def test_failed_oauth_does_not_clear_required_reauthentication(
    client: TestClient,
    configured: GmailStorage,
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failed_request(method: str, url: str, **kwargs: object) -> dict:
        raise HTTPException(401, "Gmail authorization expired; reconnect interactively")

    monkeypatch.setattr(gmail_adapter, "google_request", failed_request)
    source = expired_gmail(session)
    previous_next = source.next_run_at
    assert complete_fixture_oauth(client).status_code == 401
    session.refresh(source)
    assert source.requires_reauthentication is True and source.auth_status == "expired"
    assert source.consecutive_failures == 3 and source.next_run_at == previous_next
    assert source.last_error_code == "session_expired"


def test_wrong_mailbox_oauth_cannot_resume_existing_schedule(
    client: TestClient,
    configured: GmailStorage,
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def request(method: str, url: str, **kwargs: object) -> dict:
        if url.endswith("/profile"):
            return {"emailAddress": "different-fixture@example.test"}
        return {
            "access_token": "fixture-new",
            "refresh_token": "fixture-new-refresh",
            "scope": gmail_adapter.SCOPE,
            "expires_in": 3600,
        }

    monkeypatch.setattr(gmail_adapter, "google_request", request)
    configured.save({"account": "a" * 20, "tokens": {"access_token": "fixture-original"}})
    source = expired_gmail(session)
    assert complete_fixture_oauth(client).status_code == 409
    session.refresh(source)
    assert source.requires_reauthentication and source.auth_status == "expired"
    assert configured.load()["account"] == "a" * 20
    assert configured.load()["tokens"] == {"access_token": "fixture-original"}
    assert claim_due(session, "fixture-worker", now()) is None


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_transport_retry_is_bounded_and_does_not_replay_oauth_exchange(
    method: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts = []
    sleeps = []

    def transport(request: httpx.Request) -> httpx.Response:
        attempts.append(request.method)
        if len(attempts) == 1:
            raise httpx.ConnectError("fixture-private-network-detail", request=request)
        return httpx.Response(200, json={"messages": []})

    client_type = httpx.Client
    monkeypatch.setattr(
        gmail_adapter.httpx,
        "Client",
        lambda **kwargs: client_type(transport=httpx.MockTransport(transport), **kwargs),
    )
    monkeypatch.setattr(gmail_adapter.time, "sleep", sleeps.append)
    if method == "GET":
        assert gmail_adapter.google_request(method, "https://gmail.googleapis.com/messages") == {
            "messages": []
        }
        assert attempts == ["GET", "GET"] and sleeps == [1]
    else:
        with pytest.raises(HTTPException) as error:
            gmail_adapter.google_request(method, gmail_adapter.TOKEN_URL)
        assert error.value.status_code == 502 and "fixture-private" not in error.value.detail
        assert attempts == ["POST"] and sleeps == []


def message(identifier: str, outgoing: bool, subject: str) -> dict:
    return {
        "id": identifier,
        "threadId": "fixture-thread",
        "labelIds": ["SENT" if outgoing else "INBOX"],
        "internalDate": "1789459200000",
        "snippet": "Fictional recruitment evidence",
        "payload": {
            "headers": [
                {"name": "Subject", "value": subject},
                {"name": "To", "value": "careers@example.test"},
            ],
            "parts": [{"filename": "fixture-resume.pdf"}],
        },
    }


def test_oauth_browser_binding_one_time_and_server_only_tokens(
    client: TestClient, configured: GmailStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    def request(method: str, url: str, **kwargs: object) -> dict:
        if url.endswith("/profile"):
            return {"emailAddress": "fixture@example.test"}
        return {
            "access_token": "fixture-access",
            "refresh_token": "fixture-refresh",
            "expires_in": 3600,
            "scope": gmail_adapter.SCOPE,
        }

    monkeypatch.setattr(gmail_adapter, "google_request", request)
    start = client.post("/gmail/oauth/start")
    params = parse_qs(urlsplit(start.json()["authorization_url"]).query)
    assert params["scope"] == [gmail_adapter.SCOPE]
    assert params["code_challenge_method"] == ["S256"]
    assert "HttpOnly" in start.headers["set-cookie"]
    state = params["state"][0]
    # Production proxy forwards the HttpOnly /api/gmail cookie to /gmail.
    browser_cookie = f"whv_gmail_oauth={client.cookies.get('whv_gmail_oauth')}"
    success = client.post(
        "/gmail/oauth/callback",
        json={"code": "fixture-code", "state": state},
        headers={"Cookie": browser_cookie},
    )
    assert success.json() == {"connected": True}
    assert "fixture-refresh" not in configured.path.read_text()
    assert "fixture-access" not in client.get("/gmail/status").text
    assert (
        client.post(
            "/gmail/oauth/callback", json={"code": "fixture-code", "state": state}
        ).status_code
        == 400
    )
    start = client.post("/gmail/oauth/start").json()
    state = parse_qs(urlsplit(start["authorization_url"]).query)["state"][0]
    client.cookies.clear()
    assert (
        client.post(
            "/gmail/oauth/callback", json={"code": "fixture-code", "state": state}
        ).status_code
        == 400
    )


def test_sync_sent_inbox_and_repeated_import(
    client: TestClient, configured: GmailStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    item = job(client)
    configured.save(
        {
            "tokens": {"access_token": "fixture-access", "refresh_token": "fixture-refresh"},
            "expires": time.time() + 3600,
            "account": "fixture-account",
            "account_email": "fixture@example.test",
        }
    )
    requests = []

    def request(method: str, url: str, **kwargs: object) -> dict:
        requests.append((method, url, kwargs))
        if url.endswith("/messages"):
            return {"messages": [{"id": "sent1"}, {"id": "inbox1"}]}
        if url.endswith("sent1"):
            return message("sent1", True, "Demo Winery - Application - Vintage Cellar Hand")
        return message(
            "inbox1", False, "Demo Winery Vintage Cellar Hand - Your application was unsuccessful"
        )

    monkeypatch.setattr(gmail_adapter, "google_request", request)
    first = client.post("/gmail/sync", json={"since": "2026-09-01"})
    assert first.status_code == 200, first.text
    assert first.json()["created"] == 2
    assert client.post("/gmail/sync", json={"since": "2026-09-01"}).json()["created"] == 0
    events = client.get("/activity?provider=gmail").json()["items"]
    assert {event["proposed_status"] for event in events} == {"Applied", "Rejected"}
    assert client.get(f"/jobs/{item['id']}").json()["application"]["status"] == "Not reviewed"
    assert all(method == "GET" for method, _, _ in requests)
    assert "after:2026/09/01" in requests[0][2]["params"]["q"]
    assert "body" not in requests[1][2]["params"]["fields"]
    mask = requests[1][2]["params"]["fields"]
    assert mask.count("(") == mask.count(")")
    assert client.post("/gmail/disconnect").json()["evidence_retained"] is True
    assert not configured.path.exists()
    assert client.get("/activity").json()["total"] == 2


def test_incremental_pagination_and_refresh_after_restart(
    client: TestClient, configured: GmailStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    configured.save(
        {
            "tokens": {"access_token": "expired-fixture", "refresh_token": "fixture-refresh"},
            "expires": 0,
            "account": "fixture",
            "last_successful_sync": "2026-09-15T00:00:00+00:00",
        }
    )
    queries = []

    def request(method: str, url: str, **kwargs: object) -> dict:
        if method == "POST":
            return {"access_token": "refreshed-fixture", "expires_in": 3600}
        parameters = kwargs["params"]
        queries.append(parameters)
        return {} if parameters.get("pageToken") else {"nextPageToken": "fixture-next"}

    monkeypatch.setattr(gmail_adapter, "google_request", request)
    assert client.post("/gmail/sync", json={}).json()["has_more"] is True
    assert client.post("/gmail/sync", json={"since": "2026-09-01"}).status_code == 409
    assert client.post("/gmail/sync", json={}).json()["has_more"] is False
    assert "after:2026/09/13" in queries[0]["q"]
    assert queries[1]["pageToken"] == "fixture-next"
    restarted_storage = GmailStorage()
    assert restarted_storage.load()["tokens"]["access_token"] == "refreshed-fixture"


def test_disabled_and_redacted_errors(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gmail_enabled", False)
    assert client.get("/gmail/status").json()["connected"] is False
    assert client.post("/gmail/oauth/start").status_code == 503


def test_mailbox_links_preserve_original_evidence(
    client: TestClient, configured: GmailStorage
) -> None:
    from app.services.gmail_links import message_url

    configured.save({"account": "fixture-account", "account_email": "fixture@example.test"})
    original = "https://mail.google.com/mail/u/0/#all/sent1"
    payload = gmail_adapter.message_event(message("sent1", True, "Application"), "fixture-account")
    captured = client.post(
        "/activity/import", json={"events": [payload.model_dump(mode="json")]}
    ).json()["items"][0]
    assert captured["source_url"] == original
    assert captured["resolved_source_url"] == message_url("sent1", "fixture@example.test")
    assert parse_qs(urlsplit(captured["resolved_source_url"]).query)["authuser"] == [
        "fixture@example.test"
    ]
    # A different active account must not redirect evidence to its mailbox.
    configured.save({"account": "other-account", "account_email": "other@example.test"})
    assert client.get("/activity").json()["items"][0]["resolved_source_url"] == original
    # Disconnect preserves captured evidence and leaves its original link usable.
    configured.path.unlink()
    assert client.get("/activity").json()["items"][0]["source_url"] == original
