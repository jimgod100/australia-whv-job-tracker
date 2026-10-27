from contextlib import nullcontext
from datetime import timedelta
from pathlib import Path
from unittest.mock import MagicMock, Mock
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import sync_auth
from app.config import settings
from app.models import now
from app.services.sync_auth_manager import AuthBrowserManager
from app.services.sync_display import disable_password_storage
from app.services.sync_storage import control_path, save_control
from app.sync_models import SyncAuthSession, SyncSourceState


def test_authentication_cooperative_stop_closes_browser_without_claiming_connected(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    identifier = client.post("/sync/sources/seek/authenticate", json={}).json()["id"]
    row = session.get(SyncAuthSession, identifier)
    row.status = "starting"
    session.commit()
    stopped = False

    def navigation(*_args, **_kwargs):
        nonlocal stopped
        stopped = True

    page = Mock()
    page.goto.side_effect = navigation
    context = Mock()
    context.pages = [page]
    engine = Mock()
    engine.chromium.launch_persistent_context.return_value = context
    runtime = MagicMock()
    runtime.__enter__.return_value = engine
    monkeypatch.setattr(sync_auth, "SessionLocal", lambda: session)
    monkeypatch.setattr(sync_auth, "profile_directory", lambda _provider: tmp_path)
    monkeypatch.setattr(sync_auth, "interactive_display", lambda _identifier: nullcontext())
    monkeypatch.setattr(sync_auth, "sync_playwright", lambda: runtime)
    sync_auth.authenticate(identifier, lambda: stopped)
    context.close.assert_called_once_with()
    page.wait_for_timeout.assert_not_called()
    source = session.get(SyncSourceState, "seek")
    assert source.requires_reauthentication and source.auth_status == "login_required"
    assert session.get(SyncAuthSession, identifier).status != "completed"


@pytest.fixture
def local_control(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(settings, "sync_control_path", str(tmp_path / "control"))


def test_authentication_queued_once_and_never_claims_connected(client: TestClient) -> None:
    first = client.post("/sync/sources/seek/authenticate", json={})
    assert first.status_code == 202
    assert (
        client.post("/sync/sources/seek/authenticate", json={}).json()["id"] == first.json()["id"]
    )
    assert client.post("/sync/sources/indeed/authenticate", json={}).status_code == 409
    sources = client.get("/sync/sources").json()["items"]
    seek = next(item for item in sources if item["provider"] == "seek")
    assert seek["auth_status"] == "login_required" and seek["requires_reauthentication"]
    assert client.post("/sync/sources/gmail/authenticate", json={}).status_code == 422
    assert (
        client.post(f"/sync/authentication/{first.json()['id']}/verify", json={}).status_code == 409
    )
    assert (
        client.post(f"/sync/authentication/{first.json()['id']}/cancel", json={}).json()["status"]
        == "cancelled"
    )
    assert client.post("/sync/sources/indeed/authenticate", json={}).status_code == 202


def test_ephemeral_viewer_password_stays_in_private_file_and_url_fragment(
    client: TestClient, session: Session, local_control: None
) -> None:
    identifier = client.post("/sync/sources/seek/authenticate", json={}).json()["id"]
    row = session.get(SyncAuthSession, identifier)
    row.status = "awaiting_user"
    session.commit()
    save_control(identifier, {"password": "fixture-viewer-password"})
    result = client.get(f"/sync/authentication/{identifier}")
    assert result.headers["cache-control"] == "no-store"
    viewer = urlsplit(result.json()["viewer_url"])
    assert viewer.hostname == "localhost" and viewer.query == ""
    assert parse_qs(viewer.fragment)["password"] == ["fixture-viewer-password"]
    assert parse_qs(viewer.fragment)["scale"] == ["true"]
    assert "password" not in SyncAuthSession.__table__.columns
    assert client.get("/sync/authentication-current").json()["id"] == identifier
    assert control_path(identifier).is_file()
    assert (
        client.post(f"/sync/authentication/{identifier}/verify", json={}).json()["status"]
        == "validating"
    )
    row = session.get(SyncAuthSession, identifier)
    session.refresh(row)
    row.expires_at = now() - timedelta(seconds=1)
    session.commit()
    assert client.get(f"/sync/authentication/{identifier}").json()["viewer_url"] is None


def test_hosted_authentication_and_non_loopback_viewer_rejected(
    client: TestClient, session: Session, local_control: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "deployment_mode", "hosted")
    assert client.post("/sync/sources/seek/authenticate", json={}).status_code == 422
    monkeypatch.setattr(settings, "deployment_mode", "local")
    identifier = client.post("/sync/sources/seek/authenticate", json={}).json()["id"]
    row = session.get(SyncAuthSession, identifier)
    row.status = "awaiting_user"
    session.commit()
    save_control(identifier, {"password": "fixture-only"})
    monkeypatch.setattr(settings, "sync_auth_viewer_url", "https://example.test/viewer")
    assert client.get(f"/sync/authentication/{identifier}").status_code == 503


def test_authentication_child_isolated_and_interrupted_browser_visible(
    client: TestClient, session: Session, local_control: None
) -> None:
    identifier = client.post("/sync/sources/seek/authenticate", json={}).json()["id"]
    process = Mock()
    process.poll.return_value = None
    launch = Mock(return_value=process)
    manager = AuthBrowserManager(launcher=launch)
    manager.pump(session)
    assert launch.call_count == 1 and session.get(SyncAuthSession, identifier).status == "starting"
    assert "app.sync_auth" in launch.call_args.args[0]
    manager.pump(session)
    assert launch.call_count == 1
    process.poll.return_value = 1
    manager.pump(session)
    assert session.get(SyncAuthSession, identifier).status == "failed"
    assert session.get(SyncSourceState, "seek").requires_reauthentication
    assert session.scalar(select(SyncAuthSession)).error_code == "authentication_interrupted"


def test_password_manager_preferences_disabled_without_touching_other_preferences(
    tmp_path: Path,
) -> None:
    import json

    default = tmp_path / "Default"
    default.mkdir()
    path = default / "Preferences"
    path.write_text(json.dumps({"profile": {"other_setting": "preserved"}, "other": 1}))
    disable_password_storage(tmp_path)
    value = json.loads(path.read_text())
    assert value["credentials_enable_service"] is False
    assert value["profile"]["password_manager_enabled"] is False
    assert value["profile"]["other_setting"] == "preserved" and value["other"] == 1
