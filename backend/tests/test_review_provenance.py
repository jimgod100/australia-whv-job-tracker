from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import ExternalApplicationEvent
from tests.test_api import job
from tests.test_evidence import approve, stage


def test_manual_review_records_actor_in_both_events(client: TestClient) -> None:
    item = job(client)
    reviewed = approve(client, stage(client))
    assert reviewed["review_actor"] == "user"
    evidence = client.get(f"/jobs/{item['id']}").json()["application"]["history"][-1]["changes"][
        "external_evidence"
    ]
    assert evidence["review_actor"] == "user"
    assert evidence["description"] == "External evidence approved by user."


def test_delegated_review_requires_context_and_preserves_history(client: TestClient) -> None:
    item = job(client)
    history = item["application"]["history"]
    event = stage(client)
    decision = {"revision": 1, "status": "Applied", "review_actor": "delegated_agent"}
    endpoint = f"/activity/{event['id']}/approve"
    for invalid in ({}, {"review_note": "   "}, {"review_actor": "administrator"}):
        assert client.post(endpoint, json={**decision, **invalid}).status_code == 422
    note = "Explicit user authorization for this fictional review."
    response = client.post(endpoint, json={**decision, "review_note": note})
    assert response.status_code == 200, response.text
    assert response.json()["review_actor"] == "delegated_agent"
    assert response.json()["review_note"] == note
    after = client.get(f"/jobs/{item['id']}").json()["application"]["history"]
    assert after[:-1] == history
    evidence = after[-1]["changes"]["external_evidence"]
    assert evidence["review_actor"] == "delegated_agent"
    assert evidence["review_note"] == note
    assert evidence["description"] == (
        "External evidence approved by delegated agent under explicit user authorization."
    )


def test_legacy_projection_does_not_rewrite_historical_events(client: TestClient) -> None:
    item = job(client)
    reviewed = approve(client, stage(client))
    # Simulate an approved row written before the additive actor migration.
    sessions = app.dependency_overrides[get_db]()
    db = next(sessions)
    try:
        event = db.get(ExternalApplicationEvent, reviewed["id"])
        assert event is not None
        event.review_actor = None
        event.review_note = None
        db.commit()
    finally:
        sessions.close()
    before = client.get(f"/jobs/{item['id']}").json()["application"]["history"]
    legacy = client.get(f"/jobs/{item['id']}/timeline").json()["external_events"][0]
    assert legacy["review_actor"] == "legacy_unknown"
    assert legacy["review_note"] is None
    assert client.get(f"/jobs/{item['id']}").json()["application"]["history"] == before
