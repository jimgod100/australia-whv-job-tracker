from copy import deepcopy

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExternalApplicationEvent
from tests.test_api import job
from tests.test_sync_reconciliation import observation, reconcile

TITLE = "Seasonal Packing Operator"
RECEIPT = (
    "Your application has been received. Backpacker Job Board NZ Hey Applicant "
    f"Thank you for your application for {TITLE}. This has been sent through to the employer"
)


def receipt(**overrides):
    return observation(
        **{
            "direction": "incoming",
            "sender": "notifications@backpackerjobboard.com.au",
            "subject": "Thank you for your application (Job ID#900123)",
            "evidence_excerpt": RECEIPT,
            "raw_metadata": {},
            **overrides,
        }
    )


def advertised_job(client: TestClient, **overrides):
    return job(
        client,
        **{
            "title": TITLE,
            "company": "Fictional Packing Company",
            "source": "backpacker_jobboard",
            "source_url": "https://www.backpackerjobboard.com.au/job/900123/",
            "external_job_id": "900123",
            **overrides,
        },
    )


def test_exact_receipt_matches_advertised_identity_with_system_provenance(
    client: TestClient, session: Session
) -> None:
    target = advertised_job(client)
    data = receipt()
    original = deepcopy(data.model_dump(mode="json"))
    assert reconcile(session, data)["auto_approved"] == 1
    after = client.get(f"/jobs/{target['id']}").json()
    assert after["application"]["status"] == "Applied"
    assert after["application"]["applied_at"] is None
    assert after["application"]["response_date"] == "2026-09-15"
    assert after["specified_work_status"] == "Unclear / requires verification"
    evidence = session.scalar(select(ExternalApplicationEvent))
    assert evidence.raw_metadata["company"] is None and evidence.raw_metadata["title"] is None
    assert evidence.subject == original["subject"] and evidence.evidence_excerpt == RECEIPT
    provenance = after["application"]["history"][-1]["changes"]["external_evidence"]
    assert provenance["review_actor"] == "system"
    assert provenance["automation_rule"] == "gmail_board_confirmation_applied_v1"
    assert provenance["identity_rule"] == "gmail_backpacker_confirmation_identity_v1"
    assert provenance["advertised_job_id"] == "900123"
    assert provenance["advertised_job_provider"] == "backpacker_jobboard"
    assert reconcile(session, data)["auto_approved"] == 0
    assert client.get(f"/jobs/{target['id']}").json()["application"] == after["application"]


def test_receipt_with_missing_employer_cannot_create_job(
    client: TestClient, session: Session
) -> None:
    result = reconcile(session, receipt())
    assert result["jobs_created"] == result["auto_approved"] == 0
    assert client.get("/jobs").json()["total"] == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"sender": "sender@backpackerjobboard.com.au.evil.test"},
        {"sender": "sender@unrelated.test"},
        {"subject": "Fwd: Thank you for your application (Job ID#900123)"},
        {"subject": "Recommended job (Job ID#900123)"},
        {"evidence_excerpt": RECEIPT.rsplit("employer", 1)[0]},
        {"evidence_excerpt": "Here is an example: " + RECEIPT},
        {"evidence_excerpt": RECEIPT + " " + RECEIPT.replace(TITLE, "Other Role")},
        {"evidence_excerpt": RECEIPT.replace(TITLE, "Different Role")},
        {"raw_metadata": {"title": "Contradicting Role"}},
        {"raw_metadata": {"external_job_id": "900999"}},
        {"raw_metadata": {"company": "Different Employer"}},
    ],
)
def test_receipt_needs_consistent_literal_identity(
    client: TestClient, session: Session, changes: dict
) -> None:
    target = advertised_job(client)
    result = reconcile(session, receipt(**changes))
    assert result["jobs_created"] == result["auto_approved"] == 0
    assert client.get(f"/jobs/{target['id']}").json()["application"]["status"] == "Not reviewed"


def test_advertisement_provider_must_match_and_duplicate_identity_is_ambiguous(
    client: TestClient, session: Session
) -> None:
    advertised_job(client, source="seek")
    assert reconcile(session, receipt())["auto_approved"] == 0
    advertised_job(client)
    advertised_job(client, location="Different Location")
    assert reconcile(session, receipt())["auto_approved"] == 0


def test_board_receipt_links_to_one_existing_dated_platform_milestone(
    client: TestClient, session: Session
) -> None:
    target = advertised_job(client)
    platform = observation(
        provider="backpacker_jobboard",
        provider_event_id="fixture-platform-application",
        provider_thread_id=None,
        direction="platform",
        occurred_at=None,
        raw_metadata={
            "external_job_id": "900123",
            "platform_status": "Sent",
            "platform_application_id": "fixture-application",
            "application_date": "2026-09-15",
        },
    )
    assert reconcile(session, platform)["auto_approved"] == 1
    before = client.get(f"/jobs/{target['id']}").json()["application"]
    result = reconcile(session, receipt())
    assert result["linked"] == 1 and result["auto_approved"] == 0
    assert client.get(f"/jobs/{target['id']}").json()["application"] == before


def test_immigration_receipt_is_not_employment_confirmation(
    client: TestClient, session: Session
) -> None:
    advertised_job(client)
    data = receipt(
        sender="no.reply@homeaffairs.gov.au",
        subject="IMMI Acknowledgement of Application Received - FICTIONAL-REFERENCE",
        evidence_excerpt="We have received your application.",
        raw_metadata={"company": "Fictional Packing Company", "title": TITLE},
    )
    result = reconcile(session, data)
    assert result["jobs_created"] == result["auto_approved"] == 0
    event = session.scalar(select(ExternalApplicationEvent))
    assert event.source_type == "uncertain" and event.proposed_status is None
    original = (event.subject, event.evidence_excerpt, deepcopy(event.raw_metadata))
    event.source_type, event.proposed_status = "application_confirmation", "Applied"
    event.proposed_fields = {"response_date": "2026-09-15"}
    session.commit()
    assert reconcile(session, data)["auto_approved"] == 0
    assert event.source_type == "uncertain" and event.proposed_fields == {}
    assert (event.subject, event.evidence_excerpt, event.raw_metadata) == original
