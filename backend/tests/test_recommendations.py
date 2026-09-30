import json

from fastapi.testclient import TestClient

from tests.test_evidence import stage


def test_recommendations_are_drafts_and_preserve_discovery(client: TestClient) -> None:
    content = {
        "schema_version": "whv-recommendations-v1",
        "jobs": [
            {
                "title": "Vintage Cellar Hand",
                "company": "Fictional Winery",
                "location": "Tanunda",
                "state": "SA",
                "source": "SEEK",
                "source_url": "https://example.test/job/fixture",
                "date_discovered": "2026-09-10",
                "discovered_by": "chatgpt_daily_job_search",
                "specified_work_status": "Likely eligible",
                "specified_work_reason": "Unverified platform claim",
                "specified_work_source": "Fictional platform claim",
                "march_2027_suitability": "Good",
                "march_2027_reason": "Advertised availability requires verification",
            }
        ],
    }
    response = client.post(
        "/imports", json={"format": "recommendations", "content": json.dumps(content)}
    )
    assert response.status_code == 201, response.text
    batch = response.json()
    item = batch["items"][0]
    assert item["extracted"]["source"] == "ChatGPT Daily Search"
    assert item["extracted"]["date_discovered"] == "2026-09-10"
    assert item["extracted"]["specified_work_status"] == "Unclear / requires verification"
    assert "chatgpt_daily_job_search" in item["original"]
    assert client.get("/jobs").json()["total"] == 0
    assert client.get("/activity/recommendations").json()["items"][0]["pending"] == 1
    approved = client.post(
        f"/imports/{batch['id']}/approve",
        json={
            "decisions": [
                {
                    "id": item["id"],
                    "revision": item["revision"],
                    "action": "import",
                    "acknowledge_warnings": True,
                }
            ]
        },
    )
    assert approved.status_code == 200, approved.text
    job = client.get("/jobs").json()["items"][0]
    assert job["application"]["status"] == "Not reviewed"
    assert job["specified_work_status"] == "Unclear / requires verification"


def test_recommendation_contract_requires_provenance_and_dates(client: TestClient) -> None:
    for content in (
        {"schema_version": "unsupported", "jobs": []},
        {"schema_version": "whv-recommendations-v1", "jobs": [{"title": "Missing facts"}]},
        {
            "schema_version": "whv-recommendations-v1",
            "jobs": [
                {
                    "title": "Work",
                    "company": "Demo",
                    "location": "SA",
                    "discovered_by": "chatgpt_daily_job_search",
                    "date_discovered": "2026-09-10",
                    "whv_accepted": True,
                }
            ],
        },
    ):
        assert (
            client.post(
                "/imports", json={"format": "recommendations", "content": json.dumps(content)}
            ).status_code
            == 422
        )


def test_email_draft_keeps_missing_information_missing(client: TestClient) -> None:
    event = stage(client, raw_metadata={})
    response = client.post(f"/activity/{event['id']}/draft", json={"revision": event["revision"]})
    assert response.status_code == 200
    item = client.get(f"/imports/{response.json()['batch_id']}").json()["items"][0]
    assert "title" not in item["extracted"]
    assert "company" not in item["extracted"]
    assert item["errors"]
    assert client.get("/jobs").json()["total"] == 0
    refreshed = client.get("/activity").json()["items"][0]
    repeated = client.post(
        f"/activity/{event['id']}/draft", json={"revision": refreshed["revision"]}
    )
    assert repeated.json() == response.json()
