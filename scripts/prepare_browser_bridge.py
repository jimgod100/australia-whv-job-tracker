"""Prepare a per-user native host; Windows registration is an explicit separate option."""

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HOST_NAME = "au.whv_tracker.evidence"


def extension_id(manifest: dict) -> str:
    public = base64.b64decode(manifest["key"], validate=True)
    return (
        hashlib.sha256(public)
        .hexdigest()[:32]
        .translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop"))
    )


def prepare(repository: Path, directory: Path) -> Path:
    if directory.is_symlink():
        raise ValueError("Bridge directory must not be a symlink")
    repository, directory = repository.resolve(strict=True), directory.resolve()
    if directory == repository or repository in directory.parents:
        raise ValueError("Install the bridge outside the Git repository")
    docker = shutil.which("docker")
    if not docker:
        raise ValueError("Docker CLI must be installed before preparing the bridge")
    endpoint = subprocess.run(
        [docker, "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    ).stdout.strip()
    if not endpoint.startswith(("npipe:////./pipe/", "unix:///")):
        raise ValueError("Bridge installation requires a local Docker socket")
    for value in [str(directory), str(Path(sys.executable).resolve())]:
        if re.search(r'[\r\n%"!^&|<>]', value):
            raise ValueError("Launcher path contains unsupported shell characters")
    names = {"bridge-config.json", "host.cmd", "host.json", "native_bridge_host.py"}
    if directory.exists() and set(path.name for path in directory.iterdir()) - names:
        raise ValueError("The output directory contains unrelated files")
    directory.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        import getpass

        username = f"{os.environ.get('USERDOMAIN', '')}\\{getpass.getuser()}".lstrip("\\")
        subprocess.run(
            [
                "icacls",
                str(directory),
                "/inheritance:r",
                "/grant:r",
                f"{username}:(OI)(CI)F",
            ],
            check=True,
            capture_output=True,
            timeout=10,
        )
    else:
        directory.chmod(0o700)
    manifest = json.loads((repository / "extension/manifest.json").read_text(encoding="utf-8"))
    origin = f"chrome-extension://{extension_id(manifest)}/"
    files = {
        "bridge-config.json": json.dumps(
            {
                "repository": str(repository),
                "docker": str(Path(docker).resolve()),
                "docker_endpoint": endpoint,
                "allowed_origin": origin,
            },
            indent=2,
        ),
        "host.cmd": f'@echo off\r\n"{Path(sys.executable).resolve()}" "%~dp0native_bridge_host.py" %*\r\n',
        "host.json": json.dumps(
            {
                "name": HOST_NAME,
                "description": "Local WHV Tracker evidence import",
                "path": str(directory / "host.cmd"),
                "type": "stdio",
                "allowed_origins": [origin],
            },
            indent=2,
        ),
        "native_bridge_host.py": (repository / "scripts/native_bridge_host.py").read_text(
            encoding="utf-8"
        ),
    }
    # Refuse unrecognized existing files instead of overwriting another installation.
    existing = set(path.name for path in directory.iterdir())
    if existing - files.keys():
        raise ValueError("The output directory contains unrelated files")
    for name, content in files.items():
        target = directory / name
        if target.is_symlink():
            raise ValueError("Bridge files must not be symlinks")
        with target.open("w", encoding="utf-8", newline="") as output:
            output.write(content)
        if os.name != "nt":
            target.chmod(0o600)
    return directory / "host.json"


def register(manifest: Path) -> None:
    if os.name != "nt":
        raise ValueError("This installer registers Windows Chrome only")
    import winreg

    key = rf"Software\Google\Chrome\NativeMessagingHosts\{HOST_NAME}"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as existing:
            if Path(winreg.QueryValue(existing, None)).resolve() != manifest.resolve():
                raise ValueError("A different bridge is registered; refusing to replace it")
    except FileNotFoundError:
        pass
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as target:
        winreg.SetValueEx(target, "", 0, winreg.REG_SZ, str(manifest))


def unregister(manifest: Path) -> None:
    if os.name != "nt":
        raise ValueError("This installer registers Windows Chrome only")
    import winreg

    key = rf"Software\Google\Chrome\NativeMessagingHosts\{HOST_NAME}"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as current:
            if Path(winreg.QueryValue(current, None)).resolve() != manifest.resolve():
                raise ValueError("Refusing to unregister a different bridge")
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
    except FileNotFoundError:
        return


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument(
        "--register",
        action="store_true",
        help="Register the prepared host in current-user Chrome",
    )
    actions.add_argument(
        "--unregister",
        action="store_true",
        help="Remove only the matching current-user registration; keep files",
    )
    args = parser.parse_args()
    try:
        if args.unregister:
            unregister(args.output.resolve() / "host.json")
            print("Matching current-user registration removed; bridge files retained")
            return
        manifest = prepare(Path(__file__).resolve().parents[1], args.output)
        if args.register:
            register(manifest)
    except (ValueError, OSError, subprocess.SubprocessError):
        raise SystemExit(
            "Bridge preparation failed; check the selected folder and local Docker installation"
        ) from None
    print(
        f"Bridge prepared at {manifest}; Windows registration {'completed' if args.register else 'not performed'}"
    )


if __name__ == "__main__":
    main()
