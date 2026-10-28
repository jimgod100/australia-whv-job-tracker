from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.browser_bridge import BrowserCapture, stage_capture
from app.config import settings
from app.models import ApplicationEvent, ExternalApplicationEvent, Job, now
from app.sync_models import SyncRun, SyncRunEvidence, SyncSourceState


def capture() -> dict:
    return {
        "version": 1,
        "capture_id": str(uuid4()),
        "provider": "seek",
        "page_url": "https://au.seek.com/my-activity/applied-jobs",
        "captured_at": (now() - timedelta(seconds=2)).isoformat(),
        "events": [
            {
                "provider": "seek",
                "provider_event_id": "fixture-visible-application",
                "source_type": "platform_status",
                "direction": "platform",
                "raw_metadata": {
                    "company": "Fictional Bridge Winery",
                    "title": "Cellar Hand",
                    "platform_status": "Applied",
                },
                "evidence_excerpt": "Cellar Hand | Fictional Bridge Winery | Applied",
            }
        ],
    }


def test_direct_capture_and_retry_stage_only_once_without_claiming_authentication(
    session: Session,
) -> None:
    data = BrowserCapture.model_validate(capture())
    result = stage_capture(session, data)
    session.commit()
    assert result == {"ok": True, "created": 1, "duplicates": 0, "replayed": False}
    original = session.scalar(select(ExternalApplicationEvent))
    original_fields = deepcopy(original.raw_metadata)
    replay = stage_capture(session, data)
    assert replay == {"ok": True, "created": 0, "duplicates": 1, "replayed": True}
    assert session.scalar(select(func.count()).select_from(SyncRun)) == 1
    assert not session.scalar(select(SyncRunEvidence)).connector_verified
    assert original.raw_metadata == original_fields
    assert original.captured_at.replace(tzinfo=data.captured_at.tzinfo) == data.captured_at
    assert original.review_actor is None and original.review_status != "approved"
    assert session.scalar(select(func.count()).select_from(Job)) == 0
    assert session.scalar(select(func.count()).select_from(ApplicationEvent)) == 0
    assert session.get(SyncSourceState, "seek").enabled is False
    assert session.get(SyncSourceState, "seek").last_success_at is None


def test_new_capture_identity_reuses_original_evidence_without_overwriting(
    session: Session,
) -> None:
    data = capture()
    stage_capture(session, BrowserCapture.model_validate(data))
    session.commit()
    data["capture_id"] = str(uuid4())
    data["events"][0]["evidence_excerpt"] = "Changed upstream text must not replace original"
    assert stage_capture(session, BrowserCapture.model_validate(data))["duplicates"] == 1
    event = session.scalar(select(ExternalApplicationEvent))
    assert "Changed upstream" not in event.evidence_excerpt
    assert session.scalar(select(func.count()).select_from(ExternalApplicationEvent)) == 1


def test_capture_id_cannot_be_reused_for_different_content(session: Session) -> None:
    data = capture()
    stage_capture(session, BrowserCapture.model_validate(data))
    session.commit()
    data["events"][0]["subject"] = "Different observation"
    with pytest.raises(ValueError, match="reused"):
        stage_capture(session, BrowserCapture.model_validate(data))
    assert session.scalar(select(func.count()).select_from(SyncRun)) == 1


@pytest.mark.parametrize(
    "url",
    [
        "https://au.seek.com/jobs",
        "https://au.seek.com.evil.test/my-activity/applied-jobs",
        "https://attacker@au.seek.com/my-activity/applied-jobs",
        "http://au.seek.com/my-activity/applied-jobs",
        "https://au.seek.com/my-activity/applied-jobs?redirect=elsewhere",
    ],
)
def test_bridge_refuses_non_history_urls(url: str) -> None:
    data = capture()
    data["page_url"] = url
    with pytest.raises(ValidationError):
        BrowserCapture.model_validate(data)


@pytest.mark.parametrize(
    "change",
    ["mixed_provider", "wrong_direction", "duplicate", "too_many", "naive_time", "system_actor"],
)
def test_capture_validation_blocks_inconsistent_payloads(change: str) -> None:
    data = capture()
    if change == "mixed_provider":
        data["events"][0]["provider"] = "gmail"
    elif change == "wrong_direction":
        data["events"][0]["direction"] = "incoming"
    elif change == "duplicate":
        data["events"] *= 2
    elif change == "too_many":
        data["events"] *= 101
    elif change == "naive_time":
        data["captured_at"] = "2026-10-01T00:00:00"
    else:
        data["events"][0]["review_actor"] = "system"
    with pytest.raises(ValidationError):
        BrowserCapture.model_validate(data)


def test_bridge_is_unavailable_in_cloud_mode(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "deployment_mode", "azure")
    with pytest.raises(ValueError, match="local only"):
        stage_capture(session, BrowserCapture.model_validate(capture()))
