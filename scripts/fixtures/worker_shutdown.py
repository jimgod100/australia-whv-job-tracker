"""Synthetic-only active browser cleanup check; never use a personal profile."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from app.sync_connectors.platform import profile_directory

if os.environ.get("COMPOSE_SMOKE_DISPOSABLE") != "1":
    raise SystemExit("This fixture requires an explicitly disposable runtime")
assert os.name == "posix", "This check exercises the Linux container's SIGTERM handling"

profile = profile_directory("seek")
url = "https://fictional-fixture.example.test/applications"
with TemporaryDirectory(prefix="worker-shutdown-") as directory:
    ready = Path(directory) / "browser-ready"
    closed = Path(directory) / "browser-closed"
    running = Path(directory) / "worker-ready"
    child_code = f'''
import signal,time
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright
from app.services.sync_display import interactive_display
stopping=False
def stop(_signal,_frame):
 global stopping
 stopping=True
signal.signal(signal.SIGTERM,stop)
with interactive_display(str(uuid4())), sync_playwright() as engine:
 context=engine.chromium.launch_persistent_context({str(profile)!r},headless=False)
 try:
  page=context.pages[0]
  page.route("**/*",lambda route: route.fulfill(content_type="text/html",body="<h1>Synthetic authentication session</h1>"))
  page.goto({url!r})
  context.add_cookies([{{"name":"ci-shutdown","value":"fictional","url":{url!r},"expires":2147483647}}])
  Path({str(ready)!r}).write_text("ready")
  while not stopping: page.wait_for_timeout(100)
 finally:
  context.close()
  Path({str(closed)!r}).write_text("closed")
'''
    worker_code = f'''
import subprocess,sys,time
from pathlib import Path
from app import sync_worker
from app.database import Base,engine
from app.services.sync_auth_manager import AuthBrowserManager
Base.metadata.create_all(engine)
child=subprocess.Popen([sys.executable,"-c",{child_code!r}],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
manager=AuthBrowserManager()
manager.process=child
def tick(_db,_owner):
 if Path({str(ready)!r}).exists():
  Path({str(running)!r}).write_text(str(child.pid))
 time.sleep(0.05)
 return False
sync_worker.AuthBrowserManager=lambda: manager
sync_worker.tick=tick
sync_worker.main()
'''
    worker = subprocess.Popen(
        [sys.executable, "-c", worker_code],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    child_pid = None
    try:
        deadline = time.monotonic() + 25
        while not running.exists() and worker.poll() is None and time.monotonic() < deadline:
            time.sleep(0.1)
        assert running.exists(), "Synthetic active authentication helper did not become ready"
        child_pid = int(running.read_text())
        worker.terminate()
        assert worker.wait(timeout=20) == 0, "Worker did not handle SIGTERM gracefully"
        assert closed.exists(), "Worker left its active authentication browser running"
        assert not (profile / "SingletonLock").is_symlink(), "Browser lock survived shutdown"
        with sync_playwright() as engine:
            context = engine.chromium.launch_persistent_context(str(profile), headless=True)
            try:
                assert any(cookie["name"] == "ci-shutdown" for cookie in context.cookies([url]))
            finally:
                context.close()
    finally:
        if worker.poll() is None:
            worker.terminate()
            try:
                worker.wait(timeout=20)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait(timeout=5)
        # Only clean up the exact synthetic helper if the negative check left it alive.
        if child_pid:
            command = Path(f"/proc/{child_pid}/cmdline")
            if command.exists() and str(closed).encode() in command.read_bytes():
                os.kill(child_pid, signal.SIGTERM)

print("Active authentication helper closes on worker SIGTERM; synthetic session persists")
