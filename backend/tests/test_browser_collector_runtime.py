"""Real isolated extension/Chromium APIs; all provider traffic is synthetic and intercepted."""

import json
import shutil
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
HISTORY = "https://au.seek.com/my-activity/applied-jobs"


def card(identifier: str) -> str:
    return f"""<section data-application-record>
      <span data-field="title">Fictional Cellar Hand {identifier}</span>
      <span data-field="company">Fictional Extension Winery</span>
      <span data-field="status">Applied</span><time datetime="2026-09-15"></time>
      <a href="https://au.seek.com/job/{identifier}/">Job details</a>
      </section>"""


@pytest.mark.parametrize(
    "scenario", ["records", "pagination", "empty", "login", "redirect", "unknown"]
)
def test_real_extension_collects_without_user_history_tab(tmp_path: Path, scenario: str) -> None:
    extension = tmp_path / "extension"
    shutil.copytree(ROOT / "extension", extension)
    manifest = json.loads((extension / "manifest.json").read_text())
    # Test-only profile: grant only the declared board origins, never a real user profile.
    manifest["host_permissions"] = manifest.pop("optional_host_permissions")
    (extension / "manifest.json").write_text(json.dumps(manifest))
    with sync_playwright() as engine:
        context = engine.chromium.launch_persistent_context(
            str(tmp_path / "profile"),
            channel="chromium",
            headless=True,
            args=[f"--disable-extensions-except={extension}", f"--load-extension={extension}"],
        )
        try:

            def route(request):
                url = request.request.url
                if not url.startswith(HISTORY):
                    request.abort()
                    return
                if scenario == "redirect":
                    request.fulfill(
                        status=302,
                        headers={"Location": "https://fixture-login.example.test/sign-in"},
                    )
                    return
                if scenario == "login":
                    html = '<h1>Sign in</h1><input type="password">'
                elif scenario == "empty":
                    html = "<h1>Applications</h1><p>You have no applications</p>"
                elif scenario == "unknown":
                    html = "<h1>Applications</h1><p>Unrecognized layout</p>"
                elif "page=2" in url:
                    html = card("900222")
                else:
                    html = card("900111")
                    if scenario == "pagination":
                        html += '<a aria-label="Next page" href="?page=2">Next</a>'
                request.fulfill(content_type="text/html", body=html)

            context.route("**/*", route)
            worker = (
                context.service_workers[0]
                if context.service_workers
                else context.wait_for_event("serviceworker")
            )
            result = worker.evaluate(
                "async work => { try { return {queue: await globalThis.whvCollectHistory(work)}; } catch(e) { return {error:e.message}; } }",
                {
                    "provider": "seek",
                    "page_url": HISTORY,
                    "run_id": "11111111-1111-4111-8111-111111111111",
                    "owner": "22222222-2222-4222-8222-222222222222",
                    "sequence": 1,
                },
            )
            assert not any(page.url.startswith(HISTORY) for page in context.pages)
            if scenario in {"login", "redirect", "unknown"}:
                assert result == {
                    "error": "session_expired"
                    if scenario == "login"
                    else "login_required"
                    if scenario == "redirect"
                    else "markup_changed"
                }
            else:
                batches = result["queue"]["batches"]
                assert batches[-1]["final"]
                events = [event for batch in batches for event in batch["capture"]["events"]]
                assert len(events) == (
                    0 if scenario == "empty" else 2 if scenario == "pagination" else 1
                )
                if scenario == "empty":
                    assert batches[0]["capture"]["explicitly_empty"]
                else:
                    assert events[0]["raw_metadata"]["application_date"] == "2026-09-15"
                    assert events[0]["raw_metadata"]["external_job_id"] == "900111"
                    assert events[0]["provider"] == "seek"
        finally:
            context.close()
