from datetime import date

from fastapi.testclient import TestClient


def job(client: TestClient, **overrides: object) -> dict:
    response = client.post(
        "/jobs",
        json={
            "title": "Vintage Cellar Hand",
            "company": "Demo Winery",
            "location": "Tanunda",
            "postcode": "5352",
            **overrides,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_crud_archive_and_restore(client: TestClient) -> None:
    item = job(client)
    assert client.get(f"/jobs/{item['id']}").json()["title"] == item["title"]
    assert (
        client.patch(f"/jobs/{item['id']}", json={"priority": "High"}).json()["priority"] == "High"
    )
    assert client.delete(f"/jobs/{item['id']}").status_code == 204
    assert client.get("/jobs").json()["total"] == 0
    assert client.get("/jobs?archived=true").json()["total"] == 1
    assert client.patch(f"/jobs/{item['id']}", json={"archived": False}).status_code == 200
    assert client.get("/jobs/missing").status_code == 404


def test_filters_pagination_and_search(client: TestClient) -> None:
    job(
        client,
        category="Winery / Vintage",
        region="Barossa Valley",
        priority="High",
        date_posted="2026-09-01",
    )
    job(
        client,
        title="Packing Worker",
        company="Demo Packing",
        location="Berri",
        postcode="5343",
        category="Packaging",
        priority="Low",
    )
    for query in [
        "q=cellar",
        "postcode=5352",
        "category=Winery%20%2F%20Vintage",
        "region=Barossa%20Valley",
        "priority=High",
        "posted_from=2026-09-01&posted_to=2026-09-02",
    ]:
        assert client.get(f"/jobs?{query}").json()["total"] == 1
    assert (
        client.get("/jobs?page_size=1&page=2").json()["items"][0]["title"] == "Vintage Cellar Hand"
    )
    assert client.get("/jobs?sort=priority").json()["items"][0]["priority"] == "High"
    assert client.get("/jobs?q=%25").json()["total"] == 0
    assert client.get("/jobs?page=0").status_code == 422
    assert client.get("/jobs?status=Invented").status_code == 422


def test_workflow_history_and_summary(client: TestClient) -> None:
    item = job(client)
    app_id = item["application"]["id"]
    for state in ["Interested", "Preparing", "Applied", "Interview", "Offer"]:
        response = client.patch(f"/applications/{app_id}", json={"status": state})
        assert response.status_code == 200
    result = response.json()
    assert result["applied_at"] == date.today().isoformat()
    assert result["response_date"] == date.today().isoformat()
    assert len(result["history"]) == 6
    data = client.get("/analytics/summary").json()
    assert data["response_rate"] == 100
    assert data["applications_this_week"] == 1
    assert data["offers"] == 1
    assert client.patch(f"/applications/{app_id}", json={"status": "bad"}).status_code == 422


def test_evidence_validation_and_unknown_default(client: TestClient) -> None:
    item = job(client)
    assert item["specified_work_status"] == "Unclear / requires verification"
    assert item["whv_accepted"] is None
    url = f"/jobs/{item['id']}"
    assert (
        client.patch(url, json={"specified_work_status": "Confirmed eligible"}).status_code == 422
    )
    assert client.patch(url, json={"whv_accepted": True}).status_code == 422
    valid = {
        "specified_work_status": "Confirmed eligible",
        "specified_work_source": "Employer duty statement and official rules, assessed by user",
        "specified_work_reason": "User assessment for this worksite and duties",
        "assessed_at": "2026-09-22",
        "visa_subclass": "417",
    }
    assert client.patch(url, json=valid).status_code == 200
    assert client.patch(url, json={"specified_work_source": ""}).status_code == 422
    assert client.patch(url, json={"march_2027_reason": ""}).status_code == 422
    assert client.patch(url, json={"title": None}).status_code == 422
    assert client.patch(url, json={"source_url": "javascript:alert(1)"}).status_code == 422


def test_duplicate_merge_preserves_evidence_and_applications(client: TestClient) -> None:
    one = job(
        client,
        source="SEEK",
        source_url="https://example.com/jobs/1?utm_source=a",
        external_job_id="abc",
    )
    two = job(
        client,
        source="company career page",
        source_url="https://example.com/careers/1",
        raw_advertisement="Second original ad",
    )
    pending = client.get("/duplicates").json()
    assert len(pending) == 1
    assert "normalized title" in pending[0]["reasons"][0]
    result = client.post(f"/duplicates/{pending[0]['id']}/merge", json={"keep_job_id": one["id"]})
    assert result.status_code == 200
    assert len(result.json()["sources"]) == 2
    assert client.get("/jobs").json()["total"] == 1
    detail = client.get(f"/jobs/{one['id']}").json()
    assert detail["merged_records"][0]["application"]["id"] == two["application"]["id"]
    assert client.get(f"/jobs/{two['id']}").json()["merged_into_id"] == one["id"]
    assert (
        client.post(
            f"/duplicates/{pending[0]['id']}/merge", json={"keep_job_id": one["id"]}
        ).status_code
        == 409
    )


def test_canonical_url_external_id_and_dismiss(client: TestClient) -> None:
    job(
        client,
        source_url="https://example.com/job/123?utm_source=a",
        external_job_id="A",
        source="SEEK",
    )
    job(
        client,
        title="Different heading",
        company="Different employer",
        source_url="https://example.com/job/123?utm_source=b",
        external_job_id="A",
        source="SEEK",
    )
    duplicate = client.get("/duplicates").json()[0]
    assert len(duplicate["reasons"]) == 2
    assert client.post(f"/duplicates/{duplicate['id']}/dismiss").status_code == 200
    assert client.get("/duplicates").json() == []


def test_fuzzy_and_posting_rounds(client: TestClient) -> None:
    job(client, date_posted="2026-01-01")
    job(
        client,
        title="Vintage Cellar Hands - Casual",
        company="Demo Wineries",
        date_posted="2026-09-01",
    )
    pending = client.get("/duplicates").json()
    assert len(pending) == 1
    assert "separate recruitment round" in pending[0]["reasons"][-1]


def test_company_documents_and_no_cross_source_id_collision(client: TestClient) -> None:
    job(client, external_job_id="1", source="SEEK")
    job(client, title="Housekeeper", company="Other", source="Indeed", external_job_id="1")
    assert client.get("/duplicates").json() == []
    assert len(client.get("/companies").json()) == 2
    assert (
        client.post(
            "/documents", json={"kind": "Resume", "name": "Winery", "filename": "winery-v1.pdf"}
        ).status_code
        == 201
    )
    assert client.get("/documents").json()[0]["filename"] == "winery-v1.pdf"
