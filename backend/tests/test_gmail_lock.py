import json
import os
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.config import settings
from app.services.gmail_storage import GmailStorage


def test_lock_metadata_conflict_and_exception_cleanup(configured: GmailStorage) -> None:
    path = configured.path.with_suffix(".enc.lock")
    with pytest.raises(RuntimeError), configured.lock():
        metadata = json.loads(path.read_text())
        assert metadata["pid"] == os.getpid()
        assert metadata["hostname"] == socket.gethostname()
        assert datetime.fromisoformat(metadata["acquired_at"]).utcoffset() is not None
        with pytest.raises(HTTPException) as conflict, GmailStorage().lock():
            pass
        assert conflict.value.status_code == 409
        raise RuntimeError("Fictional operation failed")
    assert path.exists() and path.read_bytes() == b""
    with GmailStorage().lock():
        assert json.loads(path.read_text())["pid"] == os.getpid()
    assert path.read_bytes() == b""


@pytest.mark.parametrize("metadata", ["{broken", '{"pid":1,"hostname":"other-container"}'])
def test_unowned_malformed_or_stale_metadata_recovers(
    configured: GmailStorage, metadata: str
) -> None:
    path = configured.path.with_suffix(".enc.lock")
    path.write_text(metadata)
    with configured.lock():
        assert json.loads(path.read_text())["hostname"] == socket.gethostname()
    assert path.read_bytes() == b""


def child(configured: GmailStorage, crash: bool) -> subprocess.Popen[str]:
    code = """
import os,sys
from app.services.gmail_storage import GmailStorage
with GmailStorage().lock():
    print(os.getpid(), flush=True)
    if sys.argv[1] == 'crash':
        os._exit(0)
    sys.stdin.readline()
"""
    environment = {
        **os.environ,
        "GMAIL_ENABLED": "true",
        "GMAIL_CLIENT_ID": "fixture-client",
        "GMAIL_CLIENT_SECRET": "fixture-secret",
        "GMAIL_TOKEN_KEY": settings.gmail_token_key,
        "GMAIL_STORAGE_PATH": str(configured.path),
        "DATABASE_URL": "sqlite://",
    }
    return subprocess.Popen(
        [sys.executable, "-c", code, "crash" if crash else "active"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def test_process_crash_and_backend_restart_release_kernel_owner(configured: GmailStorage) -> None:
    process = child(configured, crash=True)
    output, errors = process.communicate(timeout=10)
    assert process.returncode == 0, errors
    child_pid = int(output.strip())
    path = configured.path.with_suffix(".enc.lock")
    assert json.loads(path.read_text())["pid"] == child_pid
    with GmailStorage().lock():
        assert json.loads(path.read_text())["pid"] == os.getpid()
    assert path.read_bytes() == b""


def test_real_second_process_conflicts(
    configured: GmailStorage,
) -> None:
    process = child(configured, crash=False)
    try:
        assert process.stdout is not None
        assert int(process.stdout.readline().strip()) > 0
        configured.path.with_suffix(".enc.lock").write_text("{broken")
        # Metadata is diagnostic only; stale timestamps never override kernel ownership.
        with pytest.raises(HTTPException) as conflict, configured.lock():
            pass
        assert conflict.value.status_code == 409
    finally:
        process.communicate("release\n", timeout=10)
    assert process.returncode == 0
    assert configured.path.with_suffix(".enc.lock").read_bytes() == b""
