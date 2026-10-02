"""Short-lived local-only viewer for interactive container Chromium authentication."""

import os
import secrets
import string
import subprocess
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from app.services.sync_scheduler import SyncFailure
from app.services.sync_storage import control_path, remove_control, save_control


@contextmanager
def interactive_display(session_id: str) -> Generator[None, None, None]:
    if os.name == "nt":
        yield  # Native local development displays a normal visible Chromium window.
        return
    processes: list[subprocess.Popen] = []
    password_file = control_path(session_id).with_suffix(".password")
    password = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(8))
    descriptor = os.open(password_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as output:
        output.write(password + "\n")
    # A dedicated X server has no host desktop access, clipboard bridge or file-transfer feature.
    display = f":{100 + int(session_id.replace('-', '')[:4], 16) % 1000}"
    try:
        commands = [
            ["Xvfb", display, "-screen", "0", "1280x900x24", "-nolisten", "tcp"],
            [
                "x11vnc",
                "-display",
                display,
                "-localhost",
                "-rfbport",
                "5900",
                "-forever",
                "-shared",
                "-noxdamage",
                "-noclipboard",
                "-passwdfile",
                str(password_file),
            ],
            ["websockify", "--web=/usr/share/novnc", "0.0.0.0:6080", "127.0.0.1:5900"],
        ]
        for command in commands:
            processes.append(
                subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            )
            time.sleep(0.4)
            if processes[-1].poll() is not None:
                raise SyncFailure("unavailable")
        os.environ["DISPLAY"] = display
        save_control(session_id, {"password": password})
        yield
    except (OSError, subprocess.SubprocessError):
        raise SyncFailure("unavailable") from None
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
        password_file.unlink(missing_ok=True)
        remove_control(session_id)


def disable_password_storage(profile: Path) -> None:
    import json

    directory = profile / "Default"
    directory.mkdir(mode=0o700, exist_ok=True)
    preferences = directory / "Preferences"
    if preferences.is_symlink():
        raise SyncFailure("unavailable")
    value = json.loads(preferences.read_text()) if preferences.exists() else {}
    value["credentials_enable_service"] = False
    value.setdefault("profile", {})["password_manager_enabled"] = False
    descriptor = os.open(preferences, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as output:
        json.dump(value, output)
