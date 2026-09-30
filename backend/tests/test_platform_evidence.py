import pytest
from fastapi.testclient import TestClient

from tests.test_api import job
from tests.test_evidence import approve, stage


@pytest.mark.parametrize("provider", ["seek", "indeed", "backpacker_jobboard", "company_site"])
def test_platform_proposals_and_duplicate_capture(client: TestClient, provider: str) -> None:
    item = job(client, source=provider, external_job_id="fixture-id")
    event = stage(
        client,
        provider=provider,
        direction="platform",
        occurred_at=None,
        raw_metadata={
            "external_job_id": "fixture-id",
            "platform_status": "Applied",
            "application_date": "2026-08-14",
        },
    )
    assert event["matched_job_id"] == item["id"]
    assert event["proposed_fields"]["applied_at"] == "2026-08-14"
    repeated = stage(
        client,
        provider=provider,
        direction="platform",
        raw_metadata={"platform_status": "Application unsuccessful"},
    )
    assert repeated["proposed_status"] == "Applied"
    assert client.get(f"/jobs/{item['id']}").json()["application"]["status"] == "Not reviewed"
    reviewed = approve(client, event)
    history = client.get(f"/jobs/{item['id']}").json()["application"]["history"][-1]
    assert history["changes"]["external_evidence"]["historical_backfill"] is True
    assert reviewed["approved_status"] == "Applied"
    rejected = stage(
        client,
        provider=provider,
        provider_event_id="rejected",
        direction="platform",
        occurred_at=None,
        raw_metadata={
            "external_job_id": "fixture-id",
            "platform_status": "Application unsuccessful",
            "application_date": "2026-08-14",
        },
    )
    assert rejected["proposed_status"] == "Rejected"
    # Application date is not evidence of a rejection date.
    assert "rejection_date" not in rejected["proposed_fields"]
    assert rejected["job"]["current_status"] == "Applied"


def test_viewed_status_keeps_canonical_state(client: TestClient) -> None:
    item = job(client)
    client.patch(f"/applications/{item['application']['id']}", json={"status": "Applied"})
    event = stage(
        client,
        provider="seek",
        direction="platform",
        raw_metadata={
            "company": "Demo Winery",
            "title": "Vintage Cellar Hand",
            "platform_status": "Employer viewed",
        },
    )
    assert event["proposed_status"] is None
    approve(client, event)
    application = client.get(f"/jobs/{item['id']}").json()["application"]
    assert application["status"] == "Applied"
    assert len(application["history"]) == 3
