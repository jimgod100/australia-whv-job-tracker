import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.evidence_schemas import ExternalEventInput
from app.models import ExternalApplicationEvent
from tests.test_api import job
from tests.test_sync_reconciliation import observation, reconcile

CONFIRMATION = (
    "Hi Applicant, Thank you for applying for the position of "
    "Seasonal Cellar Assistant with Fictional Estate. We appreciate your application."
)


def confirmation(**overrides: object) -> ExternalEventInput:
    return observation(
        **{
            "direction": "incoming",
            "subject": "Thanks for your interest",
            "evidence_excerpt": CONFIRMATION,
            "raw_metadata": {},
            **overrides,
        }
    )


def test_literal_confirmation_creates_audited_job_without_replacing_original(
    client: TestClient, session: Session
) -> None:
    data = confirmation()
    # Previously staged observation stays immutable when new rules interpret it.
    original = client.post("/activity/import", json={"events": [data.model_dump(mode="json")]})
    evidence_before = original.json()["items"][0]
    assert client.get("/jobs").json()["total"] == 0
    result = reconcile(session, data)
    assert result["created"] == 0 and result["duplicates"] == 1
    assert result["jobs_created"] == result["auto_approved"] == 1
    item = client.get("/jobs").json()["items"][0]
    assert item["company"] == "Fictional Estate" and item["title"] == "Seasonal Cellar Assistant"
    assert item["specified_work_status"] == "Unclear / requires verification"
    assert item["whv_accepted"] is None and item["march_2027_suitability"] == "Unknown"
    application = client.get(f"/jobs/{item['id']}").json()["application"]
    assert application["status"] == "Applied"
    # Receipt timestamp is not claimed as an exact submission date.
    assert application["applied_at"] is None and application["response_date"] == "2026-09-15"
    assert len(application["history"]) == 2
    for history in application["history"]:
        provenance = history["changes"]["external_evidence"]
        assert provenance["review_actor"] == "system"
        assert provenance["automation_version"] == 1
        assert provenance["identity_rule"] == "gmail_literal_confirmation_identity_v1"
        assert provenance["identified_company"] == item["company"]
        assert provenance["identified_title"] == item["title"]
    approved = next(h for h in application["history"] if h["status"] == "Applied")
    assert (
        approved["changes"]["external_evidence"]["automation_rule"]
        == "gmail_literal_confirmation_applied_v1"
    )
    event = session.get(ExternalApplicationEvent, evidence_before["id"])
    assert event is not None
    for field in ("raw_metadata", "subject", "evidence_excerpt", "provider_event_id"):
        assert getattr(event, field) == evidence_before[field]
    repeated = reconcile(session, data)
    assert repeated["jobs_created"] == repeated["auto_approved"] == 0
    assert client.get(f"/jobs/{item['id']}").json()["application"] == application


def test_literal_confirmation_matches_existing_unique_job(
    client: TestClient, session: Session
) -> None:
    item = job(client, title="Seasonal Cellar Assistant", company="Fictional Estate")
    before = item["application"]["history"]
    result = reconcile(session, confirmation())
    assert result["jobs_created"] == 0 and result["auto_approved"] == 1
    after = client.get(f"/jobs/{item['id']}").json()["application"]
    assert after["history"][:-1] == before


@pytest.mark.parametrize(
    "excerpt",
    [
        "Thank you for applying for the position of Seasonal Cellar Assistant with",
        "Thank you for applying for the position of Seasonal Cellar Assistant with Fictional",
        "Your application has been received.",
        "We recommend applying for the position of Seasonal Cellar Assistant with Fictional Estate.",
        "Thank you for applying. Position: Seasonal Cellar Assistant. Employer not specified.",
        "Visa application received. Thank you for applying.",
        "Here is an example confirmation: " + CONFIRMATION,
        '"' + CONFIRMATION + '"',
        "Thank you for applying for the position of Driver with HC licence with Fictional Estate.",
    ],
)
def test_incomplete_or_unrelated_identity_never_invents_job(
    client: TestClient, session: Session, excerpt: str
) -> None:
    result = reconcile(session, confirmation(evidence_excerpt=excerpt))
    assert result["jobs_created"] == result["auto_approved"] == 0
    assert client.get("/jobs").json()["total"] == 0


@pytest.mark.parametrize("subject", ["Re: Thanks for your interest", "Fwd: Confirmation"])
def test_forwarded_or_quoted_confirmation_needs_existing_identity(
    client: TestClient, session: Session, subject: str
) -> None:
    result = reconcile(session, confirmation(subject=subject))
    assert result["jobs_created"] == result["auto_approved"] == 0


@pytest.mark.parametrize(
    "overrides",
    [
        {"raw_metadata": {"company": "Different Fixture Employer"}},
        {"raw_metadata": {"title": "Different Fixture Position"}},
        {
            "evidence_excerpt": CONFIRMATION
            + " "
            + CONFIRMATION.replace("Fictional Estate", "Other Estate")
        },
    ],
)
def test_conflicting_confirmation_identity_stays_in_review(
    client: TestClient, session: Session, overrides: dict
) -> None:
    result = reconcile(session, confirmation(**overrides))
    assert result["needs_review"] == 1
    assert result["jobs_created"] == result["auto_approved"] == 0
    assert session.scalar(select(ExternalApplicationEvent)).review_status == "needs_review"


def test_ambiguous_existing_identity_never_creates_or_approves(
    client: TestClient, session: Session
) -> None:
    job(client, title="Seasonal Cellar Assistant", company="Fictional Estate")
    job(client, title="Seasonal Cellar Assistant", company="Fictional Estate", location="Berri")
    result = reconcile(session, confirmation())
    assert result["needs_match"] == 1
    assert result["jobs_created"] == result["auto_approved"] == 0


def test_undated_literal_confirmation_cannot_approve_application(
    client: TestClient, session: Session
) -> None:
    result = reconcile(session, confirmation(occurred_at=None))
    assert result["jobs_created"] == result["needs_review"] == 1
    assert result["auto_approved"] == 0
    item = client.get("/jobs").json()["items"][0]
    assert item["application"]["status"] == "Not reviewed"


def test_zero_width_formatting_does_not_replace_raw_observation(
    client: TestClient, session: Session
) -> None:
    excerpt = "\u200b" + CONFIRMATION.replace("Hi", "Hi\u200b")
    result = reconcile(session, confirmation(evidence_excerpt=excerpt))
    assert result["jobs_created"] == result["auto_approved"] == 1
    assert session.scalar(select(ExternalApplicationEvent)).evidence_excerpt == excerpt
