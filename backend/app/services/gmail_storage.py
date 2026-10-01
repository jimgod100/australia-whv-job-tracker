"""Encrypted server-only credentials and bounded sync state; no SQL token storage."""

import errno
import json
import os
import socket
import sys
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

from app.config import settings


class GmailStorage:
    def __init__(self) -> None:
        if not settings.gmail_enabled:
            raise HTTPException(503, "Gmail integration is disabled")
        if (
            not settings.gmail_client_id
            or not settings.gmail_client_secret
            or not settings.gmail_token_key
        ):
            raise HTTPException(
                503, "Configure server-side Gmail OAuth credentials and encryption key first"
            )
        try:
            self.cipher = Fernet(settings.gmail_token_key.encode())
        except (ValueError, TypeError):
            raise HTTPException(503, "Invalid Gmail encryption configuration") from None
        self.path = Path(settings.gmail_storage_path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name != "nt":
            self.path.parent.chmod(0o700)

    def load(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.cipher.decrypt(self.path.read_bytes()))
        except (InvalidToken, ValueError, OSError):
            raise HTTPException(
                503, "Gmail credential storage is unavailable; check server configuration"
            ) from None

    def save(self, value: dict) -> None:
        temporary = self.path.with_suffix(".enc.tmp")
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "wb") as output:
            output.write(self.cipher.encrypt(json.dumps(value).encode()))
        temporary.replace(self.path)

    @contextmanager
    def lock(self) -> Generator[None, None, None]:
        # Keep one inode: unlinking a released lock can split concurrent owners
        # across different files. The kernel releases ownership on process exit.
        lock_path = self.path.with_suffix(".enc.lock")
        try:
            descriptor = os.open(
                lock_path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600
            )
        except OSError:
            raise HTTPException(503, "Gmail operation lock is unavailable") from None
        try:
            self._acquire(descriptor)
        except OSError as error:
            os.close(descriptor)
            if error.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                raise HTTPException(503, "Gmail operation lock is unavailable") from None
            raise HTTPException(
                409, "Another Gmail operation is running; retry after it finishes"
            ) from None
        try:
            if sys.platform != "win32":
                os.fchmod(descriptor, 0o600)
            metadata = json.dumps(
                {
                    "version": 1,
                    "pid": os.getpid(),
                    "hostname": socket.gethostname(),
                    "acquired_at": datetime.now(UTC).isoformat(),
                }
            ).encode()
            os.lseek(descriptor, 0, os.SEEK_SET)
            os.ftruncate(descriptor, 0)
            os.write(descriptor, metadata)
            os.fsync(descriptor)
            yield
        finally:
            try:
                # Cleanup metadata while still owning the lock, not the inode.
                os.ftruncate(descriptor, 0)
            finally:
                os.close(descriptor)

    @staticmethod
    def _acquire(descriptor: int) -> None:
        if sys.platform == "win32":
            import msvcrt

            # Windows byte-range locks are mandatory. Keep the ownership byte
            # outside the bounded JSON so diagnostics remain readable.
            os.lseek(descriptor, 1 << 30, os.SEEK_SET)
            msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
