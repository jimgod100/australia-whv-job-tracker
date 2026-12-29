"""Fictional-only Chromium/VNC runtime check, piped into a disposable sync-worker."""

import socket
import sys
from pathlib import Path
from uuid import uuid4

from playwright.sync_api import sync_playwright

from app.services.sync_display import disable_password_storage, interactive_display
from app.services.sync_storage import control_path
from app.sync_connectors.platform import profile_directory

profile = profile_directory("seek")
sentinel = profile / "ci-only-marker.txt"
initial = sys.argv[1] == "initialize"
url = "https://fictional-fixture.example.test/applications"


def check_browser(headless: bool, initialize: bool) -> None:
    with sync_playwright() as engine:
        context = engine.chromium.launch_persistent_context(str(profile), headless=headless)
        try:
            page = context.pages[0]
            page.route("**/*", lambda route: route.fulfill(
                content_type="text/html", body="<h1>Fictional application-history fixture</h1>"))
            page.goto(url)
            assert page.get_by_role("heading").inner_text() == "Fictional application-history fixture"
            if initialize:
                # Synthetic cookie only. No real provider account is contacted or read.
                context.add_cookies([{"name": "ci-only", "value": "fictional-session", "url": url,
                                      "expires": 2147483647, "httpOnly": True, "secure": True}])
            else:
                assert any(cookie["name"] == "ci-only" and cookie["value"] == "fictional-session"
                           for cookie in context.cookies([url]))
        finally:
            context.close()


if initial:
    disable_password_storage(profile)
    session_id = str(uuid4())
    with interactive_display(session_id):
        with socket.create_connection(("127.0.0.1", 5900), timeout=5) as client:
            greeting = client.recv(12)
            assert greeting.startswith(b"RFB 003.")
            client.sendall(b"RFB 003.008\n")
            length = client.recv(1)[0]
            methods = client.recv(length)
            assert 2 in methods and 1 not in methods, "Viewer must require VNC authentication"
        check_browser(headless=False, initialize=True)
        assert control_path(session_id).is_file()
    assert not control_path(session_id).exists()
    sentinel.write_text("Fictional CI profile; no provider credentials", encoding="utf-8")
else:
    assert sentinel.read_text(encoding="utf-8").startswith("Fictional CI profile")
check_browser(headless=True, initialize=False)
assert Path(profile).stat().st_mode & 0o777 == 0o700
print("Synthetic visible viewer, authentication boundary and persistent Chromium session passed")
