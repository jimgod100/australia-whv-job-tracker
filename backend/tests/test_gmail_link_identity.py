import hashlib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import ExternalApplicationEvent
from app.services.gmail_links import equivalent_message_links, message_url
from app.sync_connectors.base import ProviderPage
from app.sync_models import SyncRun, SyncRunEvidence
from app.sync_worker import tick
from tests.test_email_identity import CONFIRMATION
from tests.test_sync_reconciliation import observation, reconcile
from tests.test_sync_scheduler import enabled

ADDRESS = "fixture-mailbox@example.test"
ACCOUNT = hashlib.sha256(ADDRESS.encode()).hexdigest()[:20]
IDENTIFIER = "fixture-confirmation"
EVENT_ID = f"{ACCOUNT}:{IDENTIFIER}"
LEGACY = message_url(IDENTIFIER)
SELECTED = message_url(IDENTIFIER, ADDRESS)


def test_fresh_historical_scan_verifies_alias_without_rewriting_old_run(
    client: TestClient, session: Session
) -> None:
    data = observation(
        provider_event_id=EVENT_ID,
        direction="incoming",
        subject="Thanks for your interest",
        source_url=LEGACY,
        raw_metadata={},
        evidence_excerpt=CONFIRMATION,
    )
    event_id = client.post(
        "/activity/import", json={"events": [data.model_dump(mode="json")]}
    ).json()["items"][0]["id"]
    enabled(session)
    old = SyncRun(provider="gmail", kind="historical", status="completed")
    session.add(old)
    session.flush()
    session.add(
        SyncRunEvidence(run_id=old.id, external_event_id=event_id, connector_verified=False)
    )
    fresh = SyncRun(provider="gmail", kind="historical")
    session.add(fresh)
    session.commit()
    verified = data.model_copy(update={"source_url": SELECTED})
    assert tick(session, "fresh-worker", lambda _db, _run: ProviderPage(events=[verified]))
    assert session.get(SyncRunEvidence, (old.id, event_id)).connector_verified is False
    link = session.get(SyncRunEvidence, (fresh.id, event_id))
    assert link.connector_verified is True and link.job_created and link.auto_approved
    report = client.get(f"/sync/runs/{fresh.id}/report").json()
    assert report["unique_evidence"] == report["jobs_created"] == report["auto_approved"] == 1
    event = session.get(ExternalApplicationEvent, event_id)
    assert event.source_url == LEGACY and event.review_actor == "system"
    assert len(client.get(f"/jobs/{event.matched_job_id}").json()["application"]["history"]) == 2


def test_same_mailbox_link_upgrade_can_reconcile_without_replacing_capture(
    client: TestClient, session: Session
) -> None:
    data = observation(
        provider_event_id=EVENT_ID,
        direction="incoming",
        subject="Thanks for your interest",
        source_url=LEGACY,
        raw_metadata={},
        evidence_excerpt=CONFIRMATION,
    )
    old = client.post("/activity/import", json={"events": [data.model_dump(mode="json")]})
    original = old.json()["items"][0]
    verified = data.model_copy(update={"source_url": SELECTED})
    result = reconcile(session, verified)
    assert result["duplicates"] == 1 and result["jobs_created"] == result["auto_approved"] == 1
    event = session.get(ExternalApplicationEvent, original["id"])
    assert event is not None and event.review_actor == "system"
    assert event.source_url == LEGACY
    assert event.evidence_excerpt == CONFIRMATION and event.raw_metadata == original["raw_metadata"]
    history = client.get(f"/jobs/{event.matched_job_id}").json()["application"]["history"]
    assert reconcile(session, verified)["auto_approved"] == 0
    assert client.get(f"/jobs/{event.matched_job_id}").json()["application"]["history"] == history


@pytest.mark.parametrize(
    "changed",
    [
        {"evidence_excerpt": "Different original evidence"},
        {"subject": "A different position"},
        {"occurred_at": "2026-09-16T08:00:00Z"},
        {"sender": "other-employer@example.test"},
        {"raw_metadata": {"company": "Another Fixture Company"}},
    ],
)
def test_link_alias_never_hides_a_real_observation_conflict(
    client: TestClient, session: Session, changed: dict
) -> None:
    data = observation(provider_event_id=EVENT_ID, source_url=LEGACY)
    client.post("/activity/import", json={"events": [data.model_dump(mode="json")]})
    conflicting = data.model_validate(
        {**data.model_dump(mode="json"), "source_url": SELECTED, **changed}
    )
    result = reconcile(session, conflicting)
    assert result["needs_review"] == 1
    assert result["jobs_created"] == result["auto_approved"] == 0
    assert client.get("/jobs").json()["total"] == 0


@pytest.mark.parametrize(
    "other",
    [
        message_url(IDENTIFIER, "other-mailbox@example.test"),
        message_url("other-message", ADDRESS),
        "http://mail.google.com/mail/u/0/#all/" + IDENTIFIER,
        "https://mail.google.com.evil.test/mail/u/0/#all/" + IDENTIFIER,
        "https://mail.google.com@evil.test/mail/u/0/#all/" + IDENTIFIER,
        "https://user:password@mail.google.com/mail/u/0/#all/" + IDENTIFIER,
        "https://mail.google.com:8443/mail/u/0/#all/" + IDENTIFIER,
        "https://mail.google.com/not-mail/#all/" + IDENTIFIER,
        "https://mail.google.com/mail/u/0/#all/different",
        SELECTED.replace("#all/", "&authuser=other%40example.test#all/"),
        SELECTED.replace("#all/", "&other=value#all/"),
        "https://mail.google.com/mail/?authuser=#all/" + IDENTIFIER,
        "https://mail.google.com/mail/?invalid#all/" + IDENTIFIER,
        None,
    ],
)
def test_locator_validation_rejects_wrong_account_message_and_host(other: str | None) -> None:
    assert not equivalent_message_links(LEGACY, other, EVENT_ID)


def test_generated_link_equivalence_is_symmetric_and_namespace_bound() -> None:
    assert equivalent_message_links(LEGACY, SELECTED, EVENT_ID)
    assert equivalent_message_links(SELECTED, LEGACY, EVENT_ID)
    assert equivalent_message_links(LEGACY, message_url(IDENTIFIER, ADDRESS.upper()), EVENT_ID)
    assert not equivalent_message_links(LEGACY, SELECTED, "invalid:" + IDENTIFIER)
