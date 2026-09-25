"""Run against the disposable CI Compose stack, from the repository root.

Creates fictional records and an import draft, then checks persistence after restart,
recreation and down/up without deleting volumes. Never use a personal database.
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
        raise SystemExit(
            "Set COMPOSE_SMOKE_DISPOSABLE=1 only for a disposable test stack"
        )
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
    batch = request(
        "/imports", {"format": "text", "content": "Title: CI-only saved draft"}, "POST"
    )
    compose("exec", "-T", "backend", "alembic", "check")
    compose(
        "exec",
        "-T",
        "postgres",
        "psql",
        "-U",
        "whv",
        "-d",
        "whv_tracker",
        "-c",
        "SELECT version_num FROM alembic_version",
    )
    compose("exec", "-T", "backend", "python", "-m", "app.seed")
    seeded_total = request("/jobs")["total"]
    compose("exec", "-T", "backend", "python", "-m", "app.seed")
    assert request("/jobs")["total"] == seeded_total, (
        "Repeated seed created duplicate jobs"
    )
    print("Seed operation and duplicate seed protection passed", flush=True)

    for operation in ("restart", "recreate", "down/up"):
        if operation == "restart":
            compose("restart")
        elif operation == "down/up":
            compose("down")  # Deliberately retain the named PostgreSQL volume.
        recreate = ["--force-recreate"] if operation == "recreate" else []
        compose("up", "-d", *recreate, "--wait", "--wait-timeout", "180")
        compose("ps")
        saved = request(f"/jobs/{job['id']}")
        assert saved["application"]["status"] == "Applied"
        assert saved["application"]["resume_version"] == "CI-only"
        assert len(saved["application"]["history"]) == 2
        assert request(f"/imports/{batch['id']}")["items"][0]["status"] == "pending"
        assert request("/jobs")["total"] == seeded_total
        assert request("/health")["status"] == "ok"
        with urlopen(
            f"http://localhost:3000/api/jobs/{job['id']}", timeout=20
        ) as response:
            assert json.load(response)["id"] == job["id"]
        with urlopen("http://localhost:3000/imports", timeout=20) as response:
            assert response.status == 200
        print(
            f"{operation}: health, frontend proxy and named-volume persistence passed",
            flush=True,
        )


def compose(*args: str) -> None:
    subprocess.run(["docker", "compose", *args], check=True, timeout=240)


if __name__ == "__main__":
    main()
