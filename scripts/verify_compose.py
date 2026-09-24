"""Run against the disposable CI Compose stack, from the repository root.

Creates a fictional record and import draft, recreates all containers without deleting
volumes, then checks persistence. Never run against a personal database.
"""

import json
import os
import subprocess
from urllib.request import Request, urlopen
from uuid import uuid4


def request(path: str, payload: dict | None = None, method: str = "GET") -> dict:
    req = Request(
        "http://localhost:8000" + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=20) as response:
        return json.load(response)


def main() -> None:
    if os.environ.get("COMPOSE_SMOKE_DISPOSABLE") != "1":
        raise SystemExit("Set COMPOSE_SMOKE_DISPOSABLE=1 only for a disposable test stack")
    assert request("/health")["status"] == "ok"
    with urlopen("http://localhost:3000/imports", timeout=20) as response:
        assert response.status == 200
    job = request(
        "/jobs",
        {
            "title": "Persistence smoke " + str(uuid4()),
            "company": "Fictional CI Employer",
            "location": "Barossa",
            "is_demo": True,
        },
        "POST",
    )
    request(
        f"/applications/{job['application']['id']}",
        {"status": "Applied", "resume_version": "CI-only"},
        "PATCH",
    )
    batch = request("/imports", {"format": "text", "content": "Title: CI-only saved draft"}, "POST")
    subprocess.run(["docker", "compose", "exec", "-T", "backend", "alembic", "check"], check=True)
    subprocess.run(
        ["docker", "compose", "up", "-d", "--force-recreate", "--wait", "--wait-timeout", "180"],
        check=True,
    )
    saved = request(f"/jobs/{job['id']}")
    assert saved["application"]["status"] == "Applied"
    assert saved["application"]["resume_version"] == "CI-only"
    assert len(saved["application"]["history"]) == 2
    assert request(f"/imports/{batch['id']}")["items"][0]["status"] == "pending"
    assert request("/health")["status"] == "ok"
    with urlopen("http://localhost:3000/imports", timeout=20) as response:
        assert response.status == 200
    print("All three services healthy; migration and named-volume persistence checks passed")


if __name__ == "__main__":
    main()
