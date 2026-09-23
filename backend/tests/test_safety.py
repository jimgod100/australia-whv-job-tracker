from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import settings


def test_authentication_boundary(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "api_token", "test-token-not-a-real-secret")
    assert client.get("/jobs").status_code == 401
    assert client.get("/jobs", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert (
        client.get(
            "/jobs", headers={"Authorization": "Bearer test-token-not-a-real-secret"}
        ).status_code
        == 200
    )


def test_validation_has_no_raw_payload_and_cors_is_restricted(client: TestClient) -> None:
    result = client.post(
        "/jobs", json={"title": "Sensitive original text", "company": "", "location": "x"}
    )
    assert result.status_code == 422
    assert "Sensitive original text" not in result.text
    preflight = client.options(
        "/jobs",
        headers={"Origin": "https://untrusted.example", "Access-Control-Request-Method": "POST"},
    )
    assert preflight.status_code == 400
    assert "access-control-allow-origin" not in preflight.headers
    assert client.get("/jobs").headers["x-content-type-options"] == "nosniff"


def test_identity_conflicts_and_invalid_salary(client: TestClient) -> None:
    assert client.post("/companies", json={"name": "Acme"}).status_code == 201
    assert client.post("/companies", json={"name": "ACME"}).status_code == 409
    invalid = {
        "title": "Job",
        "company": "Acme",
        "location": "Adelaide",
        "salary_min": 40,
        "salary_max": 30,
    }
    assert client.post("/jobs", json=invalid).status_code == 422
    assert (
        client.post(
            "/jobs",
            json={**invalid, "salary_max": 45, "source_url": "https://user:secret@example.com"},
        ).status_code
        == 422
    )


def test_follow_up_excludes_terminal_and_archived_jobs(client: TestClient) -> None:
    ids = []
    for status in ["Applied", "Rejected", "Withdrawn", "Accepted", "Expired"]:
        result = client.post(
            "/jobs", json={"title": status, "company": "Demo", "location": "Berri"}
        ).json()
        ids.append(result["id"])
        client.patch(
            f"/applications/{result['application']['id']}",
            json={
                "status": status,
                "follow_up_date": (date.today() - timedelta(days=2)).isoformat(),
            },
        )
    assert len(client.get("/analytics/summary").json()["follow_ups"]) == 1
    client.delete(f"/jobs/{ids[0]}")
    assert client.get("/analytics/summary").json()["follow_ups"] == []


def test_submitted_and_offers_filters_match_summary(client: TestClient) -> None:
    item = client.post(
        "/jobs", json={"title": "Job", "company": "Demo", "location": "Berri"}
    ).json()
    app_id = item["application"]["id"]
    client.patch(f"/applications/{app_id}", json={"status": "Applied"})
    client.patch(f"/applications/{app_id}", json={"status": "Accepted"})
    summary = client.get("/analytics/summary").json()
    assert client.get("/jobs?submitted=true").json()["total"] == summary["applied"] == 1
    assert client.get("/jobs?offers=true").json()["total"] == summary["offers"] == 1
