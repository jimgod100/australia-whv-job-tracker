import importlib.util
import io
import json
import struct
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/native_bridge_host.py"
spec = importlib.util.spec_from_file_location("native_bridge_host", SCRIPT)
assert spec and spec.loader
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)
ORIGIN = "chrome-extension://" + "a" * 32 + "/"


def framed(value: object) -> io.BytesIO:
    content = json.dumps(value, ensure_ascii=False).encode()
    return io.BytesIO(struct.pack("<I", len(content)) + content)


def test_partial_reads_preserve_utf8_native_framing() -> None:
    class Fragmented(io.BytesIO):
        def read(self, size: int = -1) -> bytes:
            return super().read(min(size, 3))

    value = {"excerpt": "申請紀錄"}
    assert host.read_message(Fragmented(framed(value).getvalue())) == value
    output = io.BytesIO()
    host.send_message(output, value)
    output.seek(0)
    assert host.read_message(output) == value


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"\x01",
        struct.pack("<I", 700_001),
        struct.pack("<I", 10) + b"{}",
        framed([]).getvalue(),
    ],
)
def test_invalid_native_frames_are_rejected(content: bytes) -> None:
    with pytest.raises(ValueError):
        host.read_message(io.BytesIO(content))


def test_wrong_extension_never_starts_local_process() -> None:
    def forbidden(*_args, **_kwargs):
        pytest.fail("Unregistered origin reached Docker")

    output = io.BytesIO()
    host.serve({"allowed_origin": ORIGIN}, ORIGIN.replace("a", "b"), framed({}), output, forbidden)
    output.seek(0)
    assert host.read_message(output)["ok"] is False


def test_native_forwarding_has_fixed_command_and_returns_counts_only(tmp_path: Path) -> None:
    (tmp_path / "compose.yaml").write_text("services: {}", encoding="utf-8")
    docker = tmp_path / "docker-fixture"
    docker.touch()
    received = []
    capture = {
        "subject": "literal $(command) & input",
        "events": [{"evidence_excerpt": "字" * 2500} for _ in range(60)],
    }

    def runner(command, **kwargs):
        received.append((command, kwargs))
        return SimpleNamespace(
            returncode=0, stdout=b'{"ok":true,"created":1,"duplicates":0,"replayed":false}'
        )

    output = io.BytesIO()
    host.serve(
        {
            "allowed_origin": ORIGIN,
            "repository": str(tmp_path),
            "docker": str(docker),
            "docker_endpoint": "unix:///var/run/docker.sock",
        },
        ORIGIN,
        framed({"operation": "stage_capture", "capture": capture}),
        output,
        runner,
    )
    output.seek(0)
    assert host.read_message(output)["created"] == 1
    command, options = received[0]
    assert command[-3:] == ["python", "-m", "app.browser_bridge"]
    assert capture["subject"] not in command
    assert json.loads(options["input"]) == capture
    assert len(options["input"]) <= host.MAX_BYTES
    assert not options.get("shell") and options["timeout"] == 45


def test_native_failure_hides_private_process_diagnostics(tmp_path: Path) -> None:
    (tmp_path / "compose.yaml").touch()
    docker = tmp_path / "docker"
    docker.touch()

    def failed(*_args, **_kwargs):
        return SimpleNamespace(
            returncode=1, stdout=b"private fixture input", stderr=b"private fixture details"
        )

    output = io.BytesIO()
    host.serve(
        {
            "allowed_origin": ORIGIN,
            "repository": str(tmp_path),
            "docker": str(docker),
            "docker_endpoint": "unix:///var/run/docker.sock",
        },
        ORIGIN,
        framed({"operation": "stage_capture", "capture": {}}),
        output,
        failed,
    )
    assert b"private fixture" not in output.getvalue()
    output.seek(0)
    assert host.read_message(output)["ok"] is False


def test_unrecognized_operations_are_not_executed() -> None:
    def forbidden(*_args, **_kwargs):
        pytest.fail("Unknown operation reached Docker")

    output = io.BytesIO()
    host.serve(
        {"allowed_origin": ORIGIN},
        ORIGIN,
        framed({"operation": "approve", "capture": {}}),
        output,
        forbidden,
    )
    output.seek(0)
    assert host.read_message(output)["ok"] is False


@pytest.mark.parametrize("reply", [{"ok": True}, {"ok": False, "code": "lease_expired"}])
def test_scheduled_native_operations_use_only_fixed_browser_sync_module(
    tmp_path: Path, reply: dict
):
    (tmp_path / "compose.yaml").touch()
    docker = tmp_path / "docker"
    docker.touch()
    request = (
        {"operation": "configure_browser", "provider": "seek", "enabled": True}
        if reply["ok"]
        else {"operation": "browser_failure", "provider": "seek"}
    )

    def runner(command, **kwargs):
        assert command[-3:] == ["python", "-m", "app.browser_sync"]
        assert json.loads(kwargs["input"]) == request
        assert not kwargs.get("shell")
        return SimpleNamespace(returncode=0, stdout=json.dumps(reply).encode())

    assert (
        host.forward(
            {
                "repository": str(tmp_path),
                "docker": str(docker),
                "docker_endpoint": "unix:///var/run/docker.sock",
            },
            request,
            runner,
        )
        == reply
    )


@pytest.mark.parametrize(
    "endpoint", ["ssh://remote.example", "tcp://127.0.0.1:2375", "https://remote.example"]
)
def test_remote_or_tcp_docker_endpoint_never_receives_capture(
    tmp_path: Path, endpoint: str
) -> None:
    (tmp_path / "compose.yaml").touch()
    docker = tmp_path / "docker"
    docker.touch()

    def forbidden(*_args, **_kwargs):
        pytest.fail("Nonlocal endpoint received private capture")

    output = io.BytesIO()
    host.serve(
        {
            "allowed_origin": ORIGIN,
            "repository": str(tmp_path),
            "docker": str(docker),
            "docker_endpoint": endpoint,
        },
        ORIGIN,
        framed({"operation": "stage_capture", "capture": {}}),
        output,
        forbidden,
    )
    output.seek(0)
    assert host.read_message(output)["ok"] is False
