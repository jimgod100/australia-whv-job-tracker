"""Real native-protocol -> Docker -> PostgreSQL test, only for a disposable stack."""

import base64
import hashlib
import json
import os
import struct
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from uuid import uuid4

from prepare_browser_bridge import prepare


def main() -> None:
    if os.environ.get("COMPOSE_SMOKE_DISPOSABLE") != "1":
        raise SystemExit("Native bridge verification requires a disposable Compose stack")
    api = os.environ.get("COMPOSE_SMOKE_API", "http://localhost:8000")
    with urlopen(api + "/sync/sources", timeout=15) as response:
        assert all(not item["enabled"] for item in json.load(response)["items"])
    container = subprocess.check_output(
        ["docker", "compose", "ps", "-q", "backend"], text=True
    ).strip()
    project = subprocess.check_output(
        [
            "docker",
            "inspect",
            container,
            "--format",
            '{{index .Config.Labels "com.docker.compose.project"}}',
        ],
        text=True,
    ).strip()
    root = Path(__file__).resolve().parents[1]
    key = json.loads((root / "extension/manifest.json").read_text(encoding="utf-8"))["key"]
    identifier = (
        hashlib.sha256(base64.b64decode(key))
        .hexdigest()[:32]
        .translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop"))
    )
    origin = f"chrome-extension://{identifier}/"
    event_id = "native-bridge-fixture-" + str(uuid4())
    capture = {
        "version": 1,
        "capture_id": str(uuid4()),
        "provider": "seek",
        "page_url": "https://au.seek.com/my-activity/applied-jobs",
        "captured_at": (datetime.now(UTC) - timedelta(seconds=1)).isoformat(),
        "events": [
            {
                "provider": "seek",
                "provider_event_id": event_id,
                "source_type": "platform_status",
                "direction": "platform",
                "evidence_excerpt": "Fictional native transport — 測試資料",
                "raw_metadata": {
                    "title": "Fictional native bridge fixture",
                    "company": "Fictional Bridge Company",
                    "platform_status": "Applied",
                },
            }
        ],
    }
    with TemporaryDirectory(prefix="whv-native-qa-") as temporary:
        directory = Path(temporary)
        prepare(root, directory)
        configuration = json.loads((directory / "bridge-config.json").read_text(encoding="utf-8"))
        assert configuration["allowed_origin"] == origin
        configuration["project_name"] = project
        (directory / "bridge-config.json").write_text(json.dumps(configuration), encoding="utf-8")

        def send(payload: dict | None = None) -> dict:
            message = json.dumps(
                payload or {"operation": "stage_capture", "capture": capture}, ensure_ascii=False
            ).encode("utf-8")
            command = (
                [os.environ["COMSPEC"], "/d", "/c", str(directory / "host.cmd"), origin]
                if os.name == "nt"
                else [sys.executable, str(directory / "native_bridge_host.py"), origin]
            )
            result = subprocess.run(
                command,
                input=struct.pack("<I", len(message)) + message,
                capture_output=True,
                check=True,
                timeout=60,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            assert len(result.stdout) >= 4, "Native host returned no frame"
            length = struct.unpack("<I", result.stdout[:4])[0]
            assert length == len(result.stdout) - 4
            return json.loads(result.stdout[4:])

        assert send() == {"ok": True, "created": 1, "duplicates": 0, "replayed": False}
        assert send() == {"ok": True, "created": 0, "duplicates": 1, "replayed": True}
        capture["capture_id"] = str(uuid4())
        assert send() == {"ok": True, "created": 0, "duplicates": 1, "replayed": False}
        assert send({"operation": "configure_browser", "provider": "seek", "enabled": True}) == {
            "ok": True
        }
        try:
            work = send({"operation": "poll_browser", "providers": ["seek"]})["work"]
            assert work and work["provider"] == "seek"
            automatic = json.loads(json.dumps(capture))
            automatic["capture_id"] = str(uuid4())
            automatic["captured_at"] = datetime.now(UTC).isoformat()
            automatic_id = "native-scheduled-fixture-" + str(uuid4())
            automatic["events"][0]["provider_event_id"] = automatic_id
            automatic["events"][0]["raw_metadata"].update(
                title="Fictional Scheduled Cellar Hand", application_date="2026-09-15"
            )
            payload = {
                "operation": "browser_batch",
                **{k: work[k] for k in ("provider", "run_id", "owner", "sequence")},
                "capture": automatic,
                "final": True,
            }
            reply = send(payload)
            assert reply["counts"]["auto_approved"] == reply["counts"]["jobs_created"] == 1
            assert send(payload) == {"ok": True, "counts": {}, "replayed": True}
            with urlopen(api + "/activity?provider=seek&page_size=100", timeout=15) as response:
                event = next(
                    e
                    for e in json.load(response)["items"]
                    if e["provider_event_id"] == automatic_id
                )
            assert (
                event["review_actor"] == "system"
                and event["automation_rule"] == "seek_exact_applied_v1"
            )
            with urlopen(api + "/jobs/" + event["matched_job_id"], timeout=15) as response:
                job = json.load(response)
            assert (
                job["application"]["status"] == "Applied"
                and job["application"]["applied_at"] == "2026-09-15"
            )
            assert job["specified_work_status"] == "Unclear / requires verification"
            with urlopen(Request(api + "/jobs/" + job["id"], method="DELETE"), timeout=15):
                pass
        finally:
            assert send(
                {"operation": "configure_browser", "provider": "seek", "enabled": False}
            ) == {"ok": True}
            with urlopen(
                Request(
                    api + "/sync/sources/seek",
                    data=b'{"enabled":false,"collector":"owned_browser"}',
                    headers={"Content-Type": "application/json"},
                    method="PATCH",
                ),
                timeout=15,
            ):
                pass
        print(
            "Leased native scheduler, system approval, immutable replay and collector fallback passed on real PostgreSQL"
        )
    with urlopen(api + "/activity?provider=seek&page_size=100", timeout=15) as response:
        records = [
            row for row in json.load(response)["items"] if row["provider_event_id"] == event_id
        ]
    assert len(records) == 1 and records[0]["review_status"] != "approved"
    assert records[0]["review_actor"] is None
    assert records[0]["evidence_excerpt"] == capture["events"][0]["evidence_excerpt"]
    with urlopen(api + "/sync/sources", timeout=15) as response:
        assert all(not item["enabled"] for item in json.load(response)["items"])
    print(
        "Manual native staging retained its review boundary; leased synthetic approval and replay passed separately"
    )


if __name__ == "__main__":
    main()
