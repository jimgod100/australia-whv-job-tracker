from fastapi.testclient import TestClient

from tests.test_api import job


def stage(client: TestClient, **overrides: object) -> dict:
    data = {
        "provider": "gmail",
        "provider_event_id": "fixture-message-1",
        "provider_thread_id": "fixture-thread-1",
        "direction": "outgoing",
        "subject": "Application - Vintage Cellar Hand",
        "occurred_at": "2026-09-15T09:00:00Z",
        "raw_metadata": {"company": "Demo Winery", "title": "Vintage Cellar Hand"},
        **overrides,
    }
    response = client.post("/activity/import", json={"events": [data]})
    assert response.status_code == 201, response.text
    return response.json()["items"][0]


def approve(client: TestClient, event: dict) -> dict:
    response = client.post(
        f"/activity/{event['id']}/approve",
        json={
            "revision": event["revision"],
            "status": event["proposed_status"] or event["job"]["current_status"],
            "fields": event["proposed_fields"],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_idempotent_capture_backfill_and_immutable_history(client: TestClient) -> None:
    item = job(client)
    old_history = item["application"]["history"]
    event = stage(client)
    assert event["match_confidence"] == "High"
    assert event["proposed_status"] == "Applied"
    assert client.get(f"/jobs/{item['id']}").json()["application"]["status"] == "Not reviewed"
    assert stage(client, subject="Changed upstream content")["subject"] == event["subject"]
    assert client.get("/activity").json()["total"] == 1
    reviewed = approve(client, event)
    application = client.get(f"/jobs/{item['id']}").json()["application"]
    assert application["status"] == "Applied"
    assert application["applied_at"] == "2026-09-15"
    assert application["resume_version"] is None
    assert application["history"][:-1] == old_history
    evidence = application["history"][-1]["changes"]["external_evidence"]
    assert evidence["historical_backfill"] is True
    assert evidence["occurred_at"].startswith("2026-09-15")
    assert reviewed["resulting_application_event_id"] == application["history"][-1]["id"]
    assert (
        client.post(
            f"/activity/{reviewed['id']}/approve",
            json={"revision": reviewed["revision"], "status": "Applied"},
        ).status_code
        == 409
    )
    assert (
        client.get(f"/jobs/{item['id']}/timeline").json()["external_events"][0]["review_status"]
        == "approved"
    )


def test_ambiguous_and_unmatched_require_selection(client: TestClient) -> None:
    one = job(client)
    job(client, location="Nuriootpa")
    event = stage(client)
    assert event["review_status"] == "needs_match"
    assert event["matched_job_id"] is None
    assert len(event["candidate_job_ids"]) == 2
    assert (
        client.post(
            f"/activity/{event['id']}/approve", json={"revision": 1, "status": "Applied"}
        ).status_code
        == 422
    )
    matched = client.post(
        f"/activity/{event['id']}/match", json={"revision": 1, "job_id": one["id"]}
    ).json()
    assert matched["match_confidence"] == "Manual"
    approve(client, matched)
    unmatched = stage(
        client,
        provider_event_id="unmatched",
        provider_thread_id="unrelated-thread",
        subject="Weather report",
        raw_metadata={},
    )
    assert unmatched["review_status"] == "needs_match"
    assert unmatched["proposed_status"] is None
    dismissed = client.post(f"/activity/{unmatched['id']}/dismiss", json={"revision": 1}).json()
    assert dismissed["review_status"] == "dismissed"
    assert client.get("/activity?review_status=dismissed").json()["total"] == 1


def test_conservative_incoming_classification(client: TestClient) -> None:
    job(client)
    ambiguous = stage(client, direction="incoming", subject="Unfortunately the office is closed")
    assert ambiguous["proposed_status"] is None
    rejection = stage(
        client,
        provider_event_id="reject",
        direction="incoming",
        subject="Your application was unsuccessful",
    )
    assert rejection["proposed_status"] == "Rejected"
    assert rejection["proposed_fields"]["rejection_date"] == "2026-09-15"
    invitation = stage(
        client,
        provider_event_id="interview",
        direction="incoming",
        subject="Invitation to interview",
    )
    assert invitation["proposed_status"] == "Interview"
    assert "interview_date" not in invitation["proposed_fields"]
    explicit = stage(
        client,
        provider_event_id="dated",
        direction="incoming",
        subject="Invitation to interview",
        evidence_excerpt="Interview date: 2026-10-09",
    )
    assert explicit["proposed_fields"]["interview_date"] == "2026-10-09"
    for index, subject in enumerate(
        [
            "Unfortunately you were not selected for a raffle",
            "We cannot offer you the role",
            "We are unable to invite you to an interview",
        ]
    ):
        ambiguous = stage(
            client, provider_event_id=f"negative-{index}", direction="incoming", subject=subject
        )
        assert ambiguous["proposed_status"] is None


def test_outgoing_reply_does_not_reapply_without_explicit_intent(client: TestClient) -> None:
    job(client)
    reply = stage(
        client,
        subject="Re: Application - Vintage Cellar Hand",
        evidence_excerpt="Thank you for the update.",
    )
    assert reply["proposed_status"] is None
    explicit = stage(
        client,
        provider_event_id="explicit-reply",
        subject="Re: Application - Vintage Cellar Hand",
        evidence_excerpt="Please find attached my resume for this application.",
    )
    assert explicit["proposed_status"] == "Applied"


def test_batch_approval_success_and_rollback_on_stale_application(client: TestClient) -> None:
    one = job(client)
    two = job(client, title="Fixture Packing Worker", company="Demo Packing")
    first = stage(client)
    second = stage(
        client,
        provider_event_id="second",
        provider_thread_id="second-thread",
        raw_metadata={"company": "Demo Packing", "title": "Fixture Packing Worker"},
    )
    client.patch(f"/applications/{two['application']['id']}", json={"status": "Interested"})
    decisions = {
        event["id"]: {"revision": 1, "status": "Applied", "fields": event["proposed_fields"]}
        for event in [first, second]
    }
    failed = client.post("/activity/approve-batch", json={"decisions": decisions})
    assert failed.status_code == 422
    assert client.get(f"/jobs/{one['id']}").json()["application"]["status"] == "Not reviewed"
    assert len(client.get(f"/jobs/{one['id']}").json()["application"]["history"]) == 1
    refreshed = client.post(
        f"/activity/{second['id']}/match", json={"revision": 1, "job_id": two["id"]}
    ).json()
    # Manual matches intentionally do not enter batch approval; approve individually.
    approve(client, refreshed)
    succeeded = client.post(
        "/activity/approve-batch", json={"decisions": {first["id"]: decisions[first["id"]]}}
    )
    assert succeeded.status_code == 200, succeeded.text
    assert client.get(f"/jobs/{one['id']}").json()["application"]["status"] == "Applied"


def test_stale_application_and_event_reviews_are_rejected(client: TestClient) -> None:
    item = job(client)
    event = stage(client)
    client.patch(f"/applications/{item['application']['id']}", json={"status": "Interested"})
    decision = {"revision": 1, "status": "Applied", "fields": event["proposed_fields"]}
    assert client.post(f"/activity/{event['id']}/approve", json=decision).status_code == 409
    matched = client.post(
        f"/activity/{event['id']}/match", json={"revision": 1, "job_id": item["id"]}
    ).json()
    assert client.post(f"/activity/{event['id']}/approve", json=decision).status_code == 409
    approve(client, matched)


def test_payload_security(client: TestClient) -> None:
    event = stage(client, evidence_excerpt="<p>Application</p><script>stealTokens()</script>")
    assert event["evidence_excerpt"] == "Application"
    for changes in (
        {"source_url": "javascript:alert(1)"},
        {"occurred_at": "2026-09-15T09:00:00"},
        {"raw_metadata": {"access_token": "do-not-store"}},
        {"provider": "unknown"},
    ):
        response = client.post(
            "/activity/import",
            json={
                "events": [
                    {
                        "provider": "gmail",
                        "provider_event_id": "bad",
                        "direction": "incoming",
                        **changes,
                    }
                ]
            },
        )
        assert response.status_code == 422
    assert "do-not-store" not in response.text


def test_platform_no_silent_regression_and_batch_atomicity(client: TestClient) -> None:
    item = job(client)
    client.patch(f"/applications/{item['application']['id']}", json={"status": "Rejected"})
    event = stage(
        client,
        provider="seek",
        direction="platform",
        raw_metadata={
            "company": "Demo Winery",
            "title": "Vintage Cellar Hand",
            "platform_status": "Applied",
        },
    )
    assert event["job"]["current_status"] == "Rejected"
    assert event["proposed_status"] == "Applied"
    uncertain = stage(
        client, provider_event_id="uncertain", subject="General greeting", raw_metadata={}
    )
    response = client.post(
        "/activity/approve-batch",
        json={
            "decisions": {
                event["id"]: {
                    "revision": 1,
                    "status": "Applied",
                    "fields": event["proposed_fields"],
                },
                uncertain["id"]: {"revision": 1, "status": "Applied"},
            }
        },
    )
    assert response.status_code == 422
    assert client.get(f"/jobs/{item['id']}").json()["application"]["status"] == "Rejected"
