from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExternalApplicationEvent, Job, now
from app.services.historical_reconciliation import ordering
from app.sync_connectors.base import ProviderPage
from app.sync_models import SyncRun, SyncRunEvidence, SyncSourceState
from app.sync_worker import tick
from tests.test_api import job
from tests.test_sync_reconciliation import observation
from tests.test_sync_scheduler import enabled


def test_newest_first_backfill_reconciles_in_chronological_order_and_reports(
    client: TestClient, session: Session
) -> None:
    item = job(client)
    source = enabled(session)
    run = SyncRun(provider="gmail", kind="historical", since=(now() - timedelta(days=180)).date())
    session.add(run)
    session.commit()
    rejection = observation(
        provider_event_id="a" * 20 + ":reject",
        direction="incoming",
        subject="Your application was unsuccessful",
        evidence_excerpt="",
        occurred_at="2026-09-20T08:00:00Z",
    )

    def pages(_db: Session, active: SyncRun) -> ProviderPage:
        return (
            ProviderPage(events=[observation()])
            if active.cursor.get("page")
            else ProviderPage(events=[rejection], cursor={"page": 1})
        )

    assert tick(session, "worker", pages)
    assert client.get(f"/jobs/{item['id']}").json()["application"]["status"] == "Not reviewed"
    source.next_run_at = now()
    session.commit()
    assert tick(session, "restarted-worker", pages)
    application = client.get(f"/jobs/{item['id']}").json()["application"]
    assert [event["status"] for event in application["history"]] == [
        "Not reviewed",
        "Applied",
        "Rejected",
    ]
    assert (
        application["applied_at"] == "2026-09-15" and application["rejection_date"] == "2026-09-20"
    )
    report = client.get(f"/sync/runs/{run.id}/report").json()
    assert report["unique_evidence"] == 2 and report["unique_applications"] == 1
    assert report["auto_approved"] == 2 and report["matched_existing_jobs"] == 1
    assert report["needs_review"] == report["needs_match"] == report["jobs_created"] == 0
    assert len(session.scalars(select(SyncRunEvidence)).all()) == 2
    repeat = SyncRun(provider="gmail", kind="historical", cursor={"page": 1})
    session.add(repeat)
    source.next_run_at = now()
    session.commit()
    tick(session, "worker", pages)
    assert (
        client.get(f"/jobs/{item['id']}").json()["application"]["history"] == application["history"]
    )
    assert len(session.scalars(select(ExternalApplicationEvent)).all()) == 2
    assert client.get(f"/sync/runs/{repeat.id}/report").json()["duplicates_skipped"] == 1


def test_conflicting_original_does_not_gain_connector_trust(
    client: TestClient, session: Session
) -> None:
    client.post(
        "/activity/import",
        json={
            "events": [observation(evidence_excerpt="Different original").model_dump(mode="json")]
        },
    )
    enabled(session)
    session.add(SyncRun(provider="gmail", kind="historical"))
    session.commit()
    tick(session, "worker", lambda _db, _run: ProviderPage(events=[observation()]))
    assert session.scalars(select(Job)).all() == []
    assert session.scalar(select(ExternalApplicationEvent)).review_status == "needs_review"
    assert session.scalar(select(SyncRunEvidence)).connector_verified is False


def test_historical_auto_creation_preserves_unknown_eligibility(
    client: TestClient, session: Session
) -> None:
    enabled(session)
    session.add(SyncRun(provider="gmail", kind="historical"))
    session.commit()
    tick(session, "worker", lambda _db, _run: ProviderPage(events=[observation()]))
    created = client.get("/jobs").json()["items"][0]
    assert created["specified_work_status"] == "Unclear / requires verification"
    assert created["state"] == "Unknown" and created["whv_accepted"] is None
    assert session.get(SyncSourceState, "gmail").last_success_at is not None


def test_undated_rejection_is_not_ordered_by_its_application_date(
    client: TestClient, session: Session
) -> None:
    undated = observation(
        provider="seek",
        provider_event_id="seek-undated-rejection",
        direction="platform",
        provider_thread_id=None,
        occurred_at=None,
        raw_metadata={
            "external_job_id": "fixture-job",
            "platform_status": "Application unsuccessful",
            "application_date": "2026-09-01",
        },
    )
    staged = client.post(
        "/activity/import", json={"events": [undated.model_dump(mode="json")]}
    ).json()["items"][0]
    event = session.get(ExternalApplicationEvent, staged["id"])
    assert ordering(event)[0] == datetime.max.replace(tzinfo=UTC)
    assert event.raw_metadata["application_date"] == "2026-09-01"
