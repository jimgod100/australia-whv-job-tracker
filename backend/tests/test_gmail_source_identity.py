from fastapi.testclient import TestClient

from app.services.duplicates import canonical_url
from tests.test_api import job
from tests.test_evidence import stage


def test_gmail_message_fragment_is_identity() -> None:
    first = "https://mail.google.com/mail/u/0/#all/message-one"
    second = "https://mail.google.com/mail/u/0/#all/message-two"
    assert canonical_url(first) != canonical_url(second)
    assert canonical_url(first) == canonical_url(
        "https://mail.google.com/mail/u/0/?utm_source=tracker#all/message-one"
    )
    assert canonical_url("https://mail.google.com/mail/u/0/") is None
    assert canonical_url("https://example.com/job/1#tracking") == "https://example.com/job/1"


def test_mailbox_only_url_cannot_match_a_job_with_no_source_url(client: TestClient) -> None:
    job(client)
    event = stage(
        client,
        source_url="https://mail.google.com/mail/u/0/",
        subject="General greeting",
        raw_metadata={},
    )
    assert event["matched_job_id"] is None
    assert event["candidate_job_ids"] == []
    assert event["review_status"] == "needs_match"


def test_distinct_gmail_messages_do_not_match_other_jobs(client: TestClient) -> None:
    jobs = []
    for index, title, company in (
        (1, "Cellar hand", "Fictional Vineyard"),
        (2, "Housekeeper", "Demo Roadhouse"),
    ):
        response = client.post(
            "/jobs",
            json={
                "title": title,
                "company": company,
                "location": "Unknown",
                "source": "gmail",
                "source_url": f"https://mail.google.com/mail/u/0/#all/message-{index}",
            },
        )
        assert response.status_code == 201
        jobs.append(response.json())
    assert client.get("/duplicates").json() == []
    imported = client.post(
        "/activity/import",
        json={
            "events": [
                {
                    "provider": "gmail",
                    "provider_event_id": "synthetic-message-1",
                    "direction": "outgoing",
                    "source_type": "sent_email",
                    "source_url": "https://mail.google.com/mail/u/0/#all/message-1",
                    "subject": "Application",
                }
            ]
        },
    )
    assert imported.status_code == 201
    event = imported.json()["items"][0]
    assert event["matched_job_id"] == jobs[0]["id"]
    assert event["candidate_job_ids"] == [jobs[0]["id"]]
    assert event["review_status"] == "pending"
