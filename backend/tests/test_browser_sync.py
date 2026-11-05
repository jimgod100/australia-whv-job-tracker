from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.browser_sync import dispatch
from app.config import settings
from app.models import ApplicationEvent, ExternalApplicationEvent, Job, now
from app.services.sync_scheduler import claim_due, utc
from app.sync_models import SyncRun, SyncRunEvidence, SyncSourceState
from tests.test_browser_bridge import capture


def enable(db: Session, provider="seek"):
    return dispatch(db, {"operation": "configure_browser", "provider": provider, "enabled": True})


def work(db: Session, provider="seek"):
    return dispatch(db, {"operation": "poll_browser", "providers": [provider]})["work"]


def completion(lease, *, final=True, sequence=None):
    data = capture()
    data["provider"] = lease["provider"]
    data["page_url"] = lease["page_url"]
    data["captured_at"] = now().isoformat()
    data["events"][0]["provider"] = lease["provider"]
    data["events"][0]["raw_metadata"]["application_date"] = "2026-09-15"
    return {
        "operation": "browser_batch",
        **{k: lease[k] for k in ("provider", "run_id", "owner")},
        "sequence": sequence or lease["sequence"],
        "capture": data,
        "final": final,
    }


def test_ordinary_chrome_uses_existing_safe_reconciliation_and_schedule(session: Session):
    enable(session)
    assert claim_due(session, "docker-worker", now()) is None
    lease = work(session)
    assert work(session) is None
    data = completion(lease)
    reply = dispatch(session, data)
    assert reply["counts"]["auto_approved"] == reply["counts"]["jobs_created"] == 1
    source = session.get(SyncSourceState, "seek")
    assert source.auth_status == "connected" and source.collector == "ordinary_chrome"
    assert source.records_seen == 1 and source.records_updated == 1
    assert utc(source.next_run_at) > now() + timedelta(hours=2)
    evidence = session.scalar(select(ExternalApplicationEvent))
    assert evidence.review_actor == "system" and evidence.automation_rule == "seek_exact_applied_v1"
    assert session.scalar(select(SyncRunEvidence)).connector_verified
    job = session.scalar(select(Job))
    assert job.specified_work_status == "Unclear / requires verification"
    history = session.scalar(select(func.count()).select_from(ApplicationEvent))
    assert dispatch(session, data) == {"ok": True, "counts": {}, "replayed": True}
    assert session.scalar(select(func.count()).select_from(ApplicationEvent)) == history
    assert work(session) is None


def test_batches_retain_lease_replay_safely_and_finish_once(session: Session):
    enable(session)
    lease = work(session)
    first = completion(lease, final=False)
    initial = dispatch(session, first)
    assert initial["counts"].get("auto_approved", 0) == 0
    assert session.scalar(select(func.count()).select_from(Job)) == 0
    assert work(session) is None
    assert session.get(SyncRun, lease["run_id"]).status == "running"
    assert dispatch(session, first)["replayed"]
    second = completion(lease, sequence=2)
    assert dispatch(session, second)["counts"]["duplicates"] == 1
    run = session.get(SyncRun, lease["run_id"])
    assert run.counts["created"] == 1 and run.counts["seen"] == 2
    assert run.status == "completed"
    assert len(session.scalars(select(ExternalApplicationEvent)).all()) == 1
    conflict = deepcopy(second)
    conflict["capture"]["events"][0]["subject"] = "different observation"
    with pytest.raises(ValueError, match="Reused batch"):
        dispatch(session, conflict)


@pytest.mark.parametrize(
    "change", ["owner", "run_id", "sequence", "provider", "date", "mixed", "disabled", "expired"]
)
def test_unleased_or_inconsistent_batches_cannot_approve(session: Session, change: str):
    enable(session)
    lease = work(session)
    data = completion(lease)
    if change in {"owner", "run_id"}:
        data[change] = str(uuid4())
    elif change == "sequence":
        data["sequence"] = 2
    elif change == "provider":
        data["provider"] = "indeed"
    elif change == "mixed":
        data["capture"]["events"][0]["provider"] = "indeed"
    elif change == "date":
        data["capture"]["captured_at"] = (now() - timedelta(days=1)).isoformat()
    else:
        source = session.get(SyncSourceState, "seek")
        if change == "disabled":
            source.enabled = False
        else:
            source.lease_expires_at = now() - timedelta(seconds=1)
        session.commit()
    with pytest.raises(ValueError):
        dispatch(session, data)
    session.rollback()
    assert session.scalar(select(func.count()).select_from(Job)) == 0
    assert session.scalar(select(func.count()).select_from(ExternalApplicationEvent)) == 0


def test_expired_lease_resumes_same_run_but_rejects_old_completion(session: Session):
    enable(session)
    first = work(session)
    source = session.get(SyncSourceState, "seek")
    source.lease_expires_at = now() - timedelta(seconds=1)
    session.commit()
    resumed = work(session)
    assert resumed["run_id"] == first["run_id"] and resumed["owner"] != first["owner"]
    with pytest.raises(ValueError):
        dispatch(session, completion(first))
    session.rollback()
    assert dispatch(session, completion(resumed))["ok"]


def test_provider_auth_failure_isolated_and_requires_explicit_reconnect(
    session: Session, client: TestClient
):
    enable(session)
    enable(session, "indeed")
    lease = work(session)
    dispatch(
        session,
        {
            "operation": "browser_failure",
            **{k: lease[k] for k in ("provider", "run_id", "owner")},
            "code": "captcha",
        },
    )
    assert work(session) is None
    source = session.get(SyncSourceState, "seek")
    assert source.requires_reauthentication and source.last_error_code == "captcha"
    assert work(session, "indeed")["provider"] == "indeed"
    assert client.post("/sync/sources/seek/authenticate", json={}).status_code == 409
    enable(session)
    assert work(session)["run_id"] != lease["run_id"]
    assert session.get(SyncRun, lease["run_id"]).status == "cancelled"


def test_configuration_cannot_steal_active_lease_or_disable_owned_source(session: Session):
    enable(session)
    lease = work(session)
    with pytest.raises(ValueError):
        enable(session)
    session.rollback()
    dispatch(session, completion(lease))
    source = session.get(SyncSourceState, "gmail")
    source.enabled = True
    session.commit()
    assert claim_due(session, "docker-worker", now())[0].provider == "gmail"
    assert work(session, "indeed") is None


def test_empty_history_must_be_explicit_and_does_not_create_application(session: Session):
    enable(session)
    lease = work(session)
    data = completion(lease)
    data["capture"]["events"] = []
    with pytest.raises(ValueError):
        dispatch(session, data)
    session.rollback()
    data["capture"]["explicitly_empty"] = True
    assert dispatch(session, data)["counts"]["seen"] == 0
    assert session.scalar(select(func.count()).select_from(Job)) == 0


def test_unknown_operations_and_cloud_mode_are_rejected(session: Session, monkeypatch):
    with pytest.raises(ValueError):
        dispatch(session, {"operation": "configure_browser", "provider": "gmail", "enabled": True})
    with pytest.raises(ValueError):
        dispatch(session, {"operation": "poll_browser", "providers": ["seek", "seek"]})
    monkeypatch.setattr(settings, "deployment_mode", "cloud")
    with pytest.raises(ValueError):
        enable(session)


def test_disable_invalidates_active_completion_and_api_can_restore_owned_collector(
    session: Session, client: TestClient
):
    enable(session)
    lease = work(session)
    assert client.patch("/sync/sources/seek", json={"enabled": False}).status_code == 200
    with pytest.raises(ValueError):
        dispatch(session, completion(lease))
    session.rollback()
    restored = client.patch(
        "/sync/sources/seek", json={"enabled": False, "collector": "owned_browser"}
    )
    assert restored.status_code == 200 and restored.json()["collector"] == "owned_browser"
    assert client.post("/sync/sources/seek/authenticate", json={}).status_code == 202


def test_reclaimed_batch_accepts_original_capture_time_and_never_invents_a_new_date(
    session: Session,
):
    enable(session)
    first = work(session)
    saved = completion(first)
    source = session.get(SyncSourceState, "seek")
    source.lease_expires_at = now() - timedelta(seconds=1)
    session.commit()
    resumed = work(session)
    saved["owner"] = resumed["owner"]
    saved["capture"]["capture_id"] = str(uuid4())
    assert dispatch(session, saved)["counts"]["auto_approved"] == 1
    event = session.scalar(select(ExternalApplicationEvent))
    assert event.raw_metadata["application_date"] == "2026-09-15"
    assert utc(event.captured_at).isoformat() == saved["capture"]["captured_at"]
