"""Chrome native-message host. Stdlib only; no cookies, network listener or shell input."""

import json
import os
import re
import struct
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

MAX_BYTES = 700_000


def read_exact(stream: BinaryIO, count: int) -> bytes:
    parts = bytearray()
    while len(parts) < count:
        part = stream.read(count - len(parts))
        if not part:
            raise ValueError("Truncated native message")
        parts.extend(part)
    return bytes(parts)


def read_message(stream: BinaryIO) -> dict:
    size = struct.unpack("<I", read_exact(stream, 4))[0]
    if not 1 <= size <= MAX_BYTES:
        raise ValueError("Invalid native-message size")
    value = json.loads(read_exact(stream, size))
    if not isinstance(value, dict):
        raise ValueError("Native message must be an object")
    return value


def send_message(stream: BinaryIO, value: dict) -> None:
    content = json.dumps(value, ensure_ascii=False).encode("utf-8")
    stream.write(struct.pack("<I", len(content)) + content)
    stream.flush()


def forward(config: dict, message: dict, runner: Callable = subprocess.run) -> dict:
    operation = message.get("operation")
    scheduled = operation in {
        "configure_browser",
        "poll_browser",
        "browser_batch",
        "browser_failure",
    }
    if not scheduled and (set(message) != {"operation", "capture"} or operation != "stage_capture"):
        raise ValueError("Unsupported native operation")
    repository = Path(config["repository"]).resolve(strict=True)
    docker = Path(config["docker"]).resolve(strict=True)
    endpoint = config["docker_endpoint"]
    if not isinstance(endpoint, str) or not endpoint.startswith(("npipe:////./pipe/", "unix:///")):
        raise ValueError("Only a local Docker socket is allowed")
    compose = repository / "compose.yaml"
    if not compose.is_file() or not docker.is_file():
        raise ValueError("Configured local runtime is unavailable")
    # All process arguments come from installed configuration, never from page content.
    command = [
        str(docker),
        "--host",
        endpoint,
        "compose",
        "--project-directory",
        str(repository),
        "-f",
        str(compose),
    ]
    if config.get("project_name"):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,100}", config["project_name"]):
            raise ValueError("Invalid installed project name")
        command.extend(["--project-name", config["project_name"]])
    completed = runner(
        [
            *command,
            "exec",
            "-T",
            "backend",
            "python",
            "-m",
            "app.browser_sync" if scheduled else "app.browser_bridge",
        ],
        input=json.dumps(message if scheduled else message["capture"], ensure_ascii=False).encode(
            "utf-8"
        ),
        capture_output=True,
        timeout=45,
        cwd=repository,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    if completed.returncode != 0 or len(completed.stdout) > 4096:
        raise ValueError("Local Tracker rejected the capture or is unavailable")
    reply = json.loads(completed.stdout)
    if scheduled:
        if operation in {"browser_batch", "browser_failure"} and reply == {
            "ok": False,
            "code": "lease_expired",
        }:
            return reply
        if not isinstance(reply, dict) or reply.get("ok") is not True:
            raise ValueError("Invalid local reply")
        if operation == "poll_browser":
            work = reply.get("work")
            valid = set(reply) == {"ok", "work"} and (
                work is None
                or (
                    isinstance(work, dict)
                    and set(work) == {"provider", "run_id", "owner", "page_url", "sequence"}
                    and work["provider"] in {"seek", "indeed", "backpacker_jobboard"}
                    and all(
                        isinstance(work[k], str) and re.fullmatch(r"[a-f0-9-]{36}", work[k])
                        for k in ("run_id", "owner")
                    )
                    and type(work["sequence"]) is int
                    and 1 <= work["sequence"] <= 20
                    and work["page_url"]
                    == {
                        "seek": "https://au.seek.com/my-activity/applied-jobs",
                        "indeed": "https://myjobs.indeed.com/",
                        "backpacker_jobboard": "https://www.backpackerjobboard.com.au/applications/",
                    }[work["provider"]]
                )
            )
        elif operation == "browser_batch":
            valid = (
                set(reply) == {"ok", "counts", "replayed"}
                and type(reply["replayed"]) is bool
                and isinstance(reply["counts"], dict)
                and set(reply["counts"])
                <= {
                    "seen",
                    "created",
                    "duplicates",
                    "jobs_created",
                    "auto_approved",
                    "linked",
                    "matched",
                    "needs_match",
                    "needs_review",
                    "limit_reached",
                }
                and all(
                    type(v) is int
                    and 0 <= v <= (100 if k in {"seen", "created", "duplicates"} else 2000)
                    for k, v in reply["counts"].items()
                )
            )
        else:
            valid = set(reply) == {"ok"}
        if not valid:
            raise ValueError("Invalid local reply")
        return reply
    if (
        not isinstance(reply, dict)
        or set(reply) != {"ok", "created", "duplicates", "replayed"}
        or reply["ok"] is not True
        or type(reply["created"]) is not int
        or type(reply["duplicates"]) is not int
        or not 0 <= reply["created"] <= 100
        or not 0 <= reply["duplicates"] <= 100
        or reply["created"] + reply["duplicates"] > 100
        or type(reply["replayed"]) is not bool
    ):
        raise ValueError("Invalid local reply")
    return reply


def serve(
    config: dict,
    origin: str,
    incoming: BinaryIO,
    outgoing: BinaryIO,
    runner: Callable = subprocess.run,
) -> None:
    try:
        allowed = config["allowed_origin"]
        if (
            not isinstance(allowed, str)
            or not re.fullmatch(r"chrome-extension://[a-p]{32}/", allowed)
            or origin != allowed
        ):
            raise ValueError("Unregistered extension")
        response = forward(config, read_message(incoming), runner)
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError):
        response = {
            "ok": False,
            "error": "Local browser bridge unavailable or capture rejected",
        }
    send_message(outgoing, response)


def main() -> None:
    if os.name == "nt":
        import msvcrt

        msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
        msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)
    try:
        config = json.loads(
            Path(__file__).with_name("bridge-config.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        send_message(
            sys.stdout.buffer,
            {"ok": False, "error": "Local browser bridge is not configured"},
        )
        return
    serve(
        config,
        sys.argv[1] if len(sys.argv) > 1 else "",
        sys.stdin.buffer,
        sys.stdout.buffer,
    )


if __name__ == "__main__":
    main()
