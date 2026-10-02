"""Private local browser/control storage; no provider cookies or passwords enter SQL."""

import getpass
import json
import os
import subprocess
from pathlib import Path
from uuid import UUID

from app.config import settings
from app.services.sync_scheduler import SyncFailure


def private_directory(directory: Path) -> Path:
    if directory.is_symlink():
        raise SyncFailure("unavailable")
    root = directory.expanduser().resolve()
    checkout = Path(__file__).resolve().parents[3]
    if checkout == checkout.parent:
        checkout = Path(__file__).resolve().parents[2]
    if root == checkout or checkout in root.parents:
        raise SyncFailure("unavailable")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "nt":
        username = f"{os.environ.get('USERDOMAIN', '')}\\{getpass.getuser()}".lstrip("\\")
        try:
            subprocess.run(
                ["icacls", str(root), "/inheritance:r", "/grant:r", f"{username}:(OI)(CI)F"],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            raise SyncFailure("unavailable") from None
    else:
        root.chmod(0o700)
    return root


def control_path(session_id: str) -> Path:
    identifier = str(UUID(session_id))
    return private_directory(Path(settings.sync_control_path)) / f"{identifier}.json"


def save_control(session_id: str, value: dict) -> None:
    target = control_path(session_id)
    temporary = target.with_suffix(".tmp")
    descriptor = os.open(
        temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600
    )
    with os.fdopen(descriptor, "w") as output:
        json.dump(value, output)
    temporary.replace(target)


def read_control(session_id: str) -> dict:
    path = control_path(session_id)
    if path.is_symlink():
        raise SyncFailure("unavailable")
    return json.loads(path.read_text()) if path.exists() else {}


def remove_control(session_id: str) -> None:
    control_path(session_id).unlink(missing_ok=True)
