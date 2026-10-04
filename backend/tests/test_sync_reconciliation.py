from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import sync_models  # noqa: F401
from app.evidence_schemas import ExternalEventInput
from app.models import Application, ApplicationEvent, ExternalApplicationEvent
from app.services.sync_reconciliation import reconcile_verified_event
from tests.test_api import job


def observation(**overrides: object) -> ExternalEventInput:
    return ExternalEventInput.model_validate(
        {
            "provider": "gmail",
            "provider_event_id": "a" * 20 + ":fixture-application",
            "provider_thread_id": "a" * 20 + ":fixture-thread",
            "direction": "outgoing",
            "subject": "Application for Vintage Cellar Hand",
            "evidence_excerpt": "I am applying for the advertised role. Attached my resume.",
            "occurred_at": "2026-09-15T08:00:00Z",
            "raw_metadata": {"company": "Demo Winery", "title": "Vintage Cellar Hand"},
            **overrides,
        }
    )


def reconcile(db: Session, data: ExternalEventInput) -> dict:
    result = reconcile_verified_event(db, data)
    db.commit()
    db.expire_all()
    return result


def test_system_applied_is_audited_and_repeat_is_idempotent(
    client: TestClient, session: Session
) -> None:
    item = job(client)
    old = item["application"]["history"]
    assert reconcile(session, observation())["auto_approved"] == 1
    applied = client.get(f"/jobs/{item['id']}").json()["application"]
    assert applied["applied_at"] == "2026-09-15" and applied["status"] == "Applied"
    assert applied["history"][:-1] == old
    provenance = applied["history"][-1]["changes"]["external_evidence"]
    assert provenance["review_actor"] == "system"
    assert provenance["automation_rule"] == "gmail_exact_applied_v1"
    assert provenance["automation_version"] == 1
    repeated = reconcile(session, observation())
    assert repeated["duplicates"] == 1 and repeated["auto_approved"] == 0
    assert client.get(f"/jobs/{item['id']}").json()["application"]["history"] == applied["history"]


def test_public_client_cannot_claim_system_actor(client: TestClient, session: Session) -> None:
    job(client)
    event = client.post(
        "/activity/import", json={"events": [observation().model_dump(mode="json")]}
    ).json()["items"][0]
    response = client.post(
        f"/activity/{event['id']}/approve",
        json={
            "revision": 1,
            "status": "Applied",
            "review_actor": "system",
            "review_note": "forged rule",
        },
    )
    assert response.status_code == 422
    assert session.get(ExternalApplicationEvent, event["id"]).review_status == "pending"


@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        ("Your application was unsuccessful", "Rejected"),
        ("Invitation to interview", "Interview"),
        ("Offer of employment", "Offer"),
    ],
)
def test_explicit_thread_reply_can_advance_safely(
    client: TestClient, session: Session, subject: str, expected: str
) -> None:
    item = job(client)
    reconcile(session, observation())
    result = reconcile(
        session,
        observation(
            provider_event_id="a" * 20 + ":reply",
            direction="incoming",
            subject=subject,
            evidence_excerpt="",
            occurred_at="2026-09-20T08:00:00Z",
        ),
    )
    assert result["auto_approved"] == 1
    after = client.get(f"/jobs/{item['id']}").json()["application"]
    assert after["status"] == expected and after["applied_at"] == "2026-09-15"


@pytest.mark.parametrize("status", ["Rejected", "Offer", "Accepted", "Withdrawn"])
def test_regression_and_terminal_conflicts_are_blocked(
    client: TestClient, session: Session, status: str
) -> None:
    item = job(client)
    application = session.get(Application, item["application"]["id"])
    assert application is not None
    application.status = status
    session.commit()
    original = session.scalar(select(func.count()).select_from(ApplicationEvent))
    result = reconcile(session, observation())
    assert result["needs_review"] == 1 and result["auto_approved"] == 0
    assert session.get(Application, application.id).status == status
    assert session.scalar(select(func.count()).select_from(ApplicationEvent)) == original


def test_ambiguous_or_reply_intent_never_auto_approves(
    client: TestClient, session: Session
) -> None:
    job(client)
    job(client, location="Nuriootpa")
    ambiguous = reconcile(session, observation())
    assert ambiguous["needs_match"] == 1 and ambiguous["jobs_created"] == 0
    reply = reconcile(
        session,
        observation(
            provider_event_id="a" * 20 + ":reply", subject="Re: Application for Vintage Cellar Hand"
        ),
    )
    assert reply["auto_approved"] == 0


def test_complete_metadata_auto_creates_unknown_assessments(
    client: TestClient, session: Session
) -> None:
    result = reconcile(session, observation())
    assert result["jobs_created"] == 1 and result["auto_approved"] == 1
    created = client.get("/jobs").json()["items"][0]
    assert created["state"] == "Unknown" and created["location"] == "Unknown"
    assert created["whv_accepted"] is None
    assert created["specified_work_status"] == "Unclear / requires verification"
    assert created["march_2027_suitability"] == "Unknown"
    history = client.get(f"/jobs/{created['id']}").json()["application"]["history"]
    assert len(history) == 2
    creation = next(entry for entry in history if entry["changes"].get("created"))
    provenance = creation["changes"]["external_evidence"]
    assert creation["status"] == "Not reviewed"
    assert provenance["review_actor"] == "system"
    assert provenance["automation_rule"] == "gmail_explicit_job_creation_v1"
    assert provenance["automation_version"] == 1
    assert provenance["provider_event_id"] == observation().provider_event_id
    assert provenance["occurred_at"].startswith("2026-09-15T08:00:00")
    approval = next(entry for entry in history if entry["status"] == "Applied")
    assert approval["changes"]["external_evidence"]["automation_rule"] == "gmail_exact_applied_v1"
    assert provenance["id"] == approval["changes"]["external_evidence"]["id"]
    assert reconcile(session, observation())["jobs_created"] == 0
    assert client.get(f"/jobs/{created['id']}").json()["application"]["history"] == history


def test_undated_auto_created_job_has_system_audit_without_application_approval(
    client: TestClient, session: Session
) -> None:
    data = observation(
        provider="indeed",
        direction="platform",
        provider_event_id="indeed-undated-new-job",
        provider_thread_id=None,
        occurred_at=None,
        raw_metadata={
            "company": "Demo Winery",
            "title": "Vintage Cellar Hand",
            "external_job_id": "fixture-undated-job",
            "platform_status": "Applied",
        },
    )
    result = reconcile(session, data)
    assert result["jobs_created"] == 1 and result["needs_review"] == 1
    assert result["auto_approved"] == 0
    created = client.get("/jobs").json()["items"][0]
    application = client.get(f"/jobs/{created['id']}").json()["application"]
    assert application["status"] == "Not reviewed" and application["applied_at"] is None
    assert len(application["history"]) == 1
    provenance = application["history"][0]["changes"]["external_evidence"]
    assert provenance["review_actor"] == "system"
    assert provenance["automation_rule"] == "indeed_explicit_job_creation_v1"
    assert provenance["automation_version"] == 1
    assert provenance["occurred_at"] is None and provenance["source_application_date"] is None
    event = session.get(ExternalApplicationEvent, provenance["id"])
    assert event is not None and event.review_status == "needs_review"
    assert event.review_actor is None and event.resulting_application_event_id is None
    assert created["whv_accepted"] is None
    assert created["specified_work_status"] == "Unclear / requires verification"
    repeated = reconcile(session, data)
    assert repeated["jobs_created"] == 0 and repeated["auto_approved"] == 0
    assert client.get(f"/jobs/{created['id']}").json()["application"] == application


def test_manual_creation_cannot_forge_internal_system_provenance(client: TestClient) -> None:
    item = job(client)
    assert item["application"]["history"][0]["changes"] == {"created": True}
    for field, value in (
        ("creation_evidence", {"provider": "gmail", "review_actor": "system"}),
        ("review_actor", "system"),
        ("automation_rule", "gmail_explicit_job_creation_v1"),
    ):
        response = client.post(
            "/jobs",
            json={"title": "Fixture role", "company": "Fixture company", field: value},
        )
        assert response.status_code == 422
    assert client.get("/jobs").json()["total"] == 1


def test_missing_company_or_title_stays_unmatched(client: TestClient, session: Session) -> None:
    for index, metadata in enumerate(
        ({}, {"company": "Demo Winery"}, {"title": "Vintage Cellar Hand"})
    ):
        result = reconcile(
            session,
            observation(provider_event_id="a" * 20 + f":missing-{index}", raw_metadata=metadata),
        )
        assert result["needs_match"] == 1 and result["jobs_created"] == 0
    assert client.get("/jobs").json()["total"] == 0


@pytest.mark.parametrize(
    ("first_provider", "second_provider"), [("gmail", "seek"), ("indeed", "gmail")]
)
def test_cross_source_applied_links_one_canonical_transition(
    client: TestClient, session: Session, first_provider: str, second_provider: str
) -> None:
    item = job(
        client,
        source="seek" if second_provider == "seek" else "indeed",
        external_job_id="fixture-job",
    )

    def data(provider: str) -> ExternalEventInput:
        if provider == "gmail":
            return observation()
        return observation(
            provider=provider,
            direction="platform",
            provider_event_id=f"{provider}-snapshot",
            provider_thread_id=None,
            raw_metadata={"external_job_id": "fixture-job", "platform_status": "Applied"},
        )

    assert reconcile(session, data(first_provider))["auto_approved"] == 1
    before = client.get(f"/jobs/{item['id']}").json()["application"]["history"]
    assert reconcile(session, data(second_provider))["linked"] == 1
    after = client.get(f"/jobs/{item['id']}").json()["application"]["history"]
    assert after == before
    events = session.scalars(select(ExternalApplicationEvent)).all()
    assert len(events) == 2
    assert len({event.resulting_application_event_id for event in events}) == 1


def test_undated_platform_evidence_and_stored_field_conflicts_need_review(
    client: TestClient, session: Session
) -> None:
    item = job(client, source="seek", external_job_id="fixture-job")
    unknown = observation(
        provider="seek",
        direction="platform",
        provider_event_id="seek-undated",
        occurred_at=None,
        raw_metadata={"external_job_id": "fixture-job", "platform_status": "Applied"},
    )
    assert reconcile(session, unknown)["needs_review"] == 1
    application = session.get(Application, item["application"]["id"])
    assert application is not None
    application.applied_at = date(2026, 9, 14)
    session.commit()
    assert reconcile(session, observation())["needs_review"] == 1


def test_unrelated_employer_without_thread_or_domain_needs_review(
    client: TestClient, session: Session
) -> None:
    item = job(client)
    application = session.get(Application, item["application"]["id"])
    assert application is not None
    application.status = "Applied"
    session.commit()
    result = reconcile(
        session,
        observation(
            direction="incoming", subject="Your application was unsuccessful", evidence_excerpt=""
        ),
    )
    assert result["needs_review"] == 1
    assert session.get(Application, application.id).status == "Applied"


@pytest.mark.parametrize("application_date", ["2026-09-15", "2026-09-25"])
def test_application_date_does_not_date_an_undated_rejection(
    client: TestClient, session: Session, application_date: str
) -> None:
    item = job(client, source="seek", external_job_id="fixture-job")
    reconcile(session, observation())
    before = client.get(f"/jobs/{item['id']}").json()["application"]
    result = reconcile(
        session,
        observation(
            provider="seek",
            direction="platform",
            provider_event_id="seek-undated-rejection",
            provider_thread_id=None,
            occurred_at=None,
            raw_metadata={
                "external_job_id": "fixture-job",
                "platform_status": "Application unsuccessful",
                "application_date": application_date,
            },
        ),
    )
    assert result["needs_review"] == 1
    assert result["auto_approved"] == result["linked"] == 0
    assert client.get(f"/jobs/{item['id']}").json()["application"] == before
    event = session.scalar(
        select(ExternalApplicationEvent).where(
            ExternalApplicationEvent.provider_event_id == "seek-undated-rejection"
        )
    )
    assert event.proposed_status == "Rejected" and event.proposed_fields == {}
    assert event.raw_metadata["application_date"] == application_date and event.occurred_at is None


def test_explicit_application_date_still_approves_applied_without_invented_timestamp(
    client: TestClient, session: Session
) -> None:
    item = job(client, source="seek", external_job_id="fixture-job")
    result = reconcile(
        session,
        observation(
            provider="seek",
            direction="platform",
            provider_event_id="seek-date-only-applied",
            provider_thread_id=None,
            occurred_at=None,
            raw_metadata={
                "external_job_id": "fixture-job",
                "platform_status": "Applied",
                "application_date": "2026-09-15",
            },
        ),
    )
    assert result["auto_approved"] == 1
    after = client.get(f"/jobs/{item['id']}").json()["application"]
    assert after["status"] == "Applied" and after["applied_at"] == "2026-09-15"
    assert after["history"][-1]["changes"]["external_evidence"]["occurred_at"] is None


def test_later_reply_preserves_first_response_date(client: TestClient, session: Session) -> None:
    item = job(client)
    reconcile(session, observation())
    reconcile(
        session,
        observation(
            provider_event_id="a" * 20 + ":interview",
            direction="incoming",
            subject="Invitation to interview",
            occurred_at="2026-09-17T08:00:00Z",
            evidence_excerpt="",
        ),
    )
    result = reconcile(
        session,
        observation(
            provider_event_id="a" * 20 + ":rejection",
            direction="incoming",
            subject="Your application was unsuccessful",
            occurred_at="2026-09-20T08:00:00Z",
            evidence_excerpt="",
        ),
    )
    assert result["auto_approved"] == 1
    application = client.get(f"/jobs/{item['id']}").json()["application"]
    assert (
        application["response_date"] == "2026-09-17"
        and application["rejection_date"] == "2026-09-20"
    )


def test_gmail_and_seek_rejection_reconcile_without_extra_transition(
    client: TestClient, session: Session
) -> None:
    item = job(client, source="seek", external_job_id="fixture-job")
    reconcile(session, observation())
    reconcile(
        session,
        observation(
            provider_event_id="a" * 20 + ":rejected",
            direction="incoming",
            subject="Your application was unsuccessful",
            evidence_excerpt="",
            occurred_at="2026-09-20T08:00:00Z",
        ),
    )
    before = client.get(f"/jobs/{item['id']}").json()["application"]["history"]
    result = reconcile(
        session,
        observation(
            provider="seek",
            direction="platform",
            provider_event_id="seek-rejected",
            provider_thread_id=None,
            occurred_at="2026-09-20T08:00:00Z",
            raw_metadata={
                "external_job_id": "fixture-job",
                "platform_status": "Application unsuccessful",
            },
        ),
    )
    assert result["linked"] == 1 and result["auto_approved"] == 0
    assert client.get(f"/jobs/{item['id']}").json()["application"]["history"] == before


def test_exact_id_with_conflicting_company_does_not_auto_approve(
    client: TestClient, session: Session
) -> None:
    job(client, source="seek", external_job_id="fixture-job")
    result = reconcile(
        session,
        observation(
            provider="seek",
            direction="platform",
            provider_event_id="seek-conflict",
            raw_metadata={
                "external_job_id": "fixture-job",
                "platform_status": "Applied",
                "company": "Other Fictional Company",
            },
        ),
    )
    assert result["needs_review"] == 1 and result["auto_approved"] == 0


def test_previously_staged_but_conflicting_original_is_not_replaced(
    client: TestClient, session: Session
) -> None:
    job(client)
    earlier = observation(evidence_excerpt="Original incomplete fictional evidence")
    client.post("/activity/import", json={"events": [earlier.model_dump(mode="json")]})
    result = reconcile(session, observation())
    assert result["needs_review"] == 1 and result["auto_approved"] == 0
    evidence = session.scalar(select(ExternalApplicationEvent))
    assert evidence.evidence_excerpt == "Original incomplete fictional evidence"
