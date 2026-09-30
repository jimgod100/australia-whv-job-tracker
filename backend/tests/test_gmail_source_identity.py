from fastapi.testclient import TestClient

from app.services.duplicates import canonical_url


def test_gmail_message_fragment_is_identity() -> None:
    first = "https://mail.google.com/mail/u/0/#all/message-one"
    second = "https://mail.google.com/mail/u/0/#all/message-two"
    assert canonical_url(first) != canonical_url(second)
    assert canonical_url(first) == canonical_url(
        "https://mail.google.com/mail/u/0/?utm_source=tracker#all/message-one"
    )
    assert canonical_url("https://mail.google.com/mail/u/0/") is None
    assert canonical_url("https://example.com/job/1#tracking") == "https://example.com/job/1"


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
