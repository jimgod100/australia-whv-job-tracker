"""Encrypted server-only credentials and bounded sync state; no SQL token storage."""

import json
import os
from collections.abc import Generator
from contextlib import contextmanager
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
        lock_path = self.path.with_suffix(".enc.lock")
        try:
            descriptor = os.open(lock_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            raise HTTPException(
                409, "Another Gmail operation is running; retry after it finishes"
            ) from None
        try:
            yield
        finally:
            os.close(descriptor)
            lock_path.unlink(missing_ok=True)
