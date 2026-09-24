import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

AD = "Title: Vintage Cellar Hand\nCompany: Demo Valley\nLocation: Barossa\nState: SA"


def stage(client: TestClient, content: str = AD, format: str = "text") -> dict:
    response = client.post("/imports", json={"format": format, "content": content})
    assert response.status_code == 201, response.text
    return response.json()


def approve(client: TestClient, batch: dict, **options: object):
    item = batch["items"][0]
    return client.post(
        f"/imports/{batch['id']}/approve",
        json={
            "decisions": [
                {"id": item["id"], "revision": item["revision"], "action": "import", **options}
            ]
        },
    )


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "https://user:secret@example.com",
        "https://",
        "https://bad host/path",
        "https://example.com:bad",
        "https://[broken",
    ],
)
def test_invalid_urls(client: TestClient, url: str):
    assert client.post("/imports", json={"format": "url", "content": url}).status_code == 422
    assert client.get("/imports").json() == []


def test_url_is_not_fetched_and_incomplete_text_stays_unknown(client: TestClient):
    batch = stage(client, "https://example.com/job", "url")
    assert "title" in batch["items"][0]["missing"]
    assert approve(client, batch, acknowledge_warnings=True).status_code == 422
    batch = stage(client, "Fantastic regional opportunity! 88 days eligible.")
    item = batch["items"][0]
    assert "title" not in item["extracted"]
    assert "specified_work_status" not in item["extracted"]
    assert item["original"].endswith("88 days eligible.")
    assert client.get("/jobs").json()["total"] == 0


def test_multi_ad_atomic_approval_and_retry(client: TestClient):
    batch = stage(
        client, AD + "\n---\nTitle: Packer\nCompany: Demo Pack\nLocation: Riverland\nState: SA"
    )
    assert len(batch["items"]) == 2
    decisions = [{"id": i["id"], "revision": 1, "action": "import"} for i in batch["items"]]
    for _ in range(2):
        result = client.post(f"/imports/{batch['id']}/approve", json={"decisions": decisions})
        assert result.status_code == 200, result.text
    assert client.get("/jobs").json()["total"] == 2


def test_atomic_rollback_on_invalid_second_item(client: TestClient):
    batch = stage(client, AD + "\n---\nTitle: Missing facts")
    decisions = [{"id": i["id"], "revision": 1, "action": "import"} for i in batch["items"]]
    assert (
        client.post(f"/imports/{batch['id']}/approve", json={"decisions": decisions}).status_code
        == 422
    )
    assert client.get("/jobs").json()["total"] == 0
    assert all(
        i["status"] == "pending" for i in client.get(f"/imports/{batch['id']}").json()["items"]
    )


def test_conflicts_and_duplicate_acknowledgement(client: TestClient):
    batch = stage(client, AD + "\nCompany: Another employer")
    assert "Conflicting" in batch["items"][0]["warnings"][0]
    assert approve(client, batch).status_code == 409
    assert approve(client, batch, acknowledge_warnings=True).status_code == 200
    duplicate = stage(client, AD)
    assert duplicate["items"][0]["matches"]
    assert approve(client, duplicate).status_code == 409
    within = stage(client, AD + "\n---\n" + AD)
    assert within["items"][0]["batch_matches"] == [2]


@pytest.mark.parametrize(
    "content",
    [
        "title,title\nx,y",
        "title,job_title\nx,y",
        "title,company\nx",
        "title,company\nx,y,z",
        "unknown\nvalue",
        'title,company\n"unclosed,y',
    ],
)
def test_csv_validation(client: TestClient, content: str):
    assert client.post("/imports", json={"format": "csv", "content": content}).status_code == 422


def test_csv_quoted_multiline_and_evidence_claims(client: TestClient):
    batch = stage(
        client,
        'title,company,location,state,description,whv_accepted,specified_work_status\nCellar Hand,Demo,Barossa,SA,"Packing, cleaning\nand loading",yes,Confirmed eligible',
        "csv",
    )
    item = batch["items"][0]
    assert item["extracted"]["description"] == "Packing, cleaning\nand loading"
    assert "whv_accepted" not in item["extracted"]
    assert "specified_work_status" not in item["extracted"]
    result = approve(client, batch, acknowledge_warnings=True)
    assert result.status_code == 200
    job = client.get(f"/jobs/{result.json()['items'][0]['job_id']}").json()
    assert job["specified_work_status"] == "Unclear / requires verification"
    assert job["whv_accepted"] is None


def test_review_edit_revision_and_eligibility_validation(client: TestClient):
    batch = stage(client)
    item = batch["items"][0]
    fields = {**item["extracted"], "specified_work_status": "Confirmed eligible"}
    path = f"/imports/{batch['id']}/{item['id']}"
    edited = client.patch(path, json={"revision": 1, "fields": fields})
    assert edited.status_code == 200
    assert edited.json()["items"][0]["errors"]
    assert approve(client, batch).status_code == 409
    assert approve(client, edited.json()).status_code == 422
    assert client.patch(path, json={"revision": 1, "fields": fields}).status_code == 409


def test_attach_preserves_rejection_and_detects_repost(client: TestClient):
    old = client.post(
        "/jobs",
        json={
            "title": "Vintage Cellar Hand",
            "company": "Demo Valley",
            "location": "Barossa",
            "date_posted": "2026-01-01",
        },
    ).json()
    app_id = old["application"]["id"]
    client.patch(f"/applications/{app_id}", json={"status": "Applied", "applied_at": "2026-01-02"})
    client.patch(
        f"/applications/{app_id}", json={"status": "Rejected", "rejection_date": "2026-01-05"}
    )
    batch = stage(client, AD + "\nDate posted: 2026-09-20\nURL: https://example.com/repost")
    match = batch["items"][0]["matches"][0]
    assert "Possible new advertisement for a previously rejected position" in match["flags"]
    result = approve(
        client, batch, action="attach", target_job_id=old["id"], acknowledge_warnings=True
    )
    assert result.status_code == 200, result.text
    job = client.get(f"/jobs/{old['id']}").json()
    assert job["application"]["status"] == "Rejected"
    assert len(job["application"]["history"]) == 4
    assert len(job["sources"]) == 2
    assert client.get("/jobs").json()["total"] == 1


def test_export_restores_application_snapshot_only_when_approved(client: TestClient):
    original = {
        "title": "Packer",
        "company": "Demo",
        "location": "Riverland",
        "state": "SA",
        "application": {
            "status": "Rejected",
            "applied_at": "2026-01-01",
            "history": [{"status": "Applied", "created_at": "2026-01-01T00:00:00Z"}],
        },
    }
    original["sources"] = [
        {"source": "SEEK", "url": "https://example.com/source", "external_job_id": "export-123"}
    ]
    batch = stage(client, json.dumps({"jobs": [original]}), "json")
    result = approve(client, batch, acknowledge_warnings=True, restore_application_history=True)
    assert result.status_code == 200, result.text
    exported = client.get("/imports/export").json()["jobs"][0]
    assert exported["application"]["status"] == "Rejected"
    assert any(s["external_job_id"] == "export-123" for s in exported["sources"])
    assert (
        exported["application"]["history"][-1]["changes"]["imported_application_snapshot"][
            "history"
        ]
        == original["application"]["history"]
    )


def test_attention_is_advisory_and_missing_state_blocks_import(client: TestClient):
    batch = stage(client, AD.replace("\nState: SA", ""))
    assert approve(client, batch).status_code == 422
    old = client.post(
        "/jobs",
        json={
            "title": "Packer",
            "company": "Demo",
            "location": "Riverland",
            "closing_date": str(date.today() - timedelta(days=1)),
        },
    ).json()
    assert "Possibly expired: closing date passed" in old["attention"]
    assert old["application"]["status"] == "Not reviewed"
    assert client.get("/jobs", params={"attention": "Possibly expired"}).json()["total"] == 1


def test_daily_attention_filters_and_review_audit(client: TestClient):
    batch = stage(client)
    imported = approve(client, batch).json()["items"][0]
    job = client.get(f"/jobs/{imported['job_id']}").json()
    assert "Previously reviewed" in job["attention"]
    assert client.get("/jobs", params={"attention": "Previously reviewed"}).json()["total"] == 1
    client.patch(
        f"/applications/{job['application']['id']}",
        json={"status": "Applied", "follow_up_date": str(date.today())},
    )
    assert client.get("/jobs", params={"attention": "Follow-up this week"}).json()["total"] == 1
    client.patch(f"/applications/{job['application']['id']}", json={"status": "Rejected"})
    assert client.get("/jobs", params={"attention": "Previously applied"}).json()["total"] == 1
    assert client.get("/jobs", params={"attention": "Previously rejected"}).json()["total"] == 1
    assert client.get("/jobs", params={"attention": "Follow-up this week"}).json()["total"] == 0


def test_duplicate_external_identity_before_import(client: TestClient):
    client.post(
        "/jobs",
        json={
            "title": "Role one",
            "company": "Employer one",
            "location": "Adelaide",
            "source": "SEEK",
            "external_job_id": "123",
        },
    )
    batch = stage(
        client,
        "Title: Renamed role\nCompany: Renamed employer\nLocation: Riverland\nState: SA\nSource: SEEK\nExternal job ID: 123",
    )
    assert any("external job ID" in reason for reason in batch["items"][0]["matches"][0]["reasons"])


def test_malformed_export_and_oversized_batch(client: TestClient):
    for content in ('{"jobs": [1]}', '{"jobs": "wrong"}', '{"salary_min": NaN}', "not JSON"):
        assert (
            client.post("/imports", json={"format": "json", "content": content}).status_code == 422
        )
    assert (
        client.post(
            "/imports", json={"format": "text", "content": "\n---\n".join([AD] * 101)}
        ).status_code
        == 422
    )


def test_invalid_exported_evidence_rolls_back(client: TestClient):
    original = {
        "title": "Packer",
        "company": "Demo",
        "location": "Riverland",
        "state": "SA",
        "application": {"status": "Applied"},
        "sources": [{"url": "javascript:alert(1)"}],
    }
    batch = stage(client, json.dumps(original), "json")
    assert (
        approve(
            client, batch, acknowledge_warnings=True, restore_application_history=True
        ).status_code
        == 422
    )
    assert client.get("/jobs").json()["total"] == 0


def test_original_whitespace_is_retained(client: TestClient):
    original = "  " + AD + "\n\n"
    batch = stage(client, original)
    assert batch["items"][0]["original"] == original


def test_batch_external_identity_and_unknown_names(client: TestClient):
    batch = stage(
        client, "Source: SEEK\nExternal job ID: 42\n---\nSource: SEEK\nExternal job ID: 42"
    )
    assert batch["items"][0]["batch_matches"] == [2]
    assert "external job ID" in batch["items"][0]["batch_matching_reasons"]["2"][0]
    unknown = stage(client, "Unlabelled first advertisement\n---\nUnlabelled second advertisement")
    assert unknown["items"][0]["batch_matches"] == []
