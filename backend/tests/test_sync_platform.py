from collections.abc import Generator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Error, sync_playwright

from app.config import settings
from app.services.sync_scheduler import SyncFailure
from app.sync_connectors import platform


@pytest.fixture(scope="module")
def browser() -> Generator[Browser, None, None]:
    with sync_playwright() as engine:
        browser = engine.chromium.launch()
        yield browser
        browser.close()


def page_at(browser: Browser, provider: str, html: str):
    page = browser.new_page()
    page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=html))
    page.goto(platform.HISTORY_URLS[provider])
    return page


def test_backpacker_real_table_shape_excludes_cover_letter_and_preserves_status(
    browser: Browser,
) -> None:
    html = '<table id="manage-applications"><tr><th>Application</th><th>Job</th><th>Cover letter</th></tr>'
    for index, status in enumerate(("Sent", "Viewed", "Deleted")):
        html += f"<tr><td>Status: {status}<br>Date: 21/09/2026 10:22<br>Application ID: {index + 100}</td><td>Job title: Fictional Role {index}<br>Job status: Paused<br>Job ID: {index + 200}</td><td>PRIVATE COVER LETTER MUST NOT CAPTURE</td></tr>"
    page = page_at(browser, "backpacker_jobboard", html + "</table>")
    try:
        platform.validate_history(page, "backpacker_jobboard")
        platform.install_reader(page, "backpacker_jobboard")
        first = platform.capture(page, 0)
        assert first == platform.capture(page, 0)
        assert len(first["events"]) == 3
        assert [item["raw_metadata"]["platform_status"] for item in first["events"]] == [
            "Sent",
            "Viewed",
            "Deleted",
        ]
        assert first["events"][0]["raw_metadata"]["application_date"] == "2026-09-21"
        assert all(
            item["occurred_at"] is None and item["raw_metadata"]["company"] is None
            for item in first["events"]
        )
        assert all(item["raw_metadata"]["application_date"] is None for item in first["events"][1:])
        assert "PRIVATE COVER LETTER" not in str(first)
        assert first["events"][0]["raw_metadata"]["platform_application_id"] == "100"
        assert first["events"][0]["raw_metadata"]["external_job_id"] == "200"
    finally:
        page.close()


def test_capture_batches_all_visible_records_without_silent_truncation(browser: Browser) -> None:
    page = page_at(
        browser,
        "seek",
        "".join(
            f'<article data-application-record><span data-field="title">Fixture {index}</span></article>'
            for index in range(105)
        ),
    )
    try:
        platform.install_reader(page, "seek")
        first, second = platform.capture(page, 0), platform.capture(page, 100)
        assert first["visible_record_count"] == second["visible_record_count"] == 105
        assert len(first["events"]) == 100 and len(second["events"]) == 5
        assert platform.capture(page, 200)["events"] == []
        with pytest.raises(Error, match="at most 100"):
            page.evaluate("async () => await whvCapture(document, location.href)")
    finally:
        page.close()


@pytest.mark.parametrize(
    ("html", "code"),
    [
        ('<input type="password">', "session_expired"),
        ("<h1>Verify you are human</h1>", "captcha"),
        ("<h1>Performing security verification</h1><iframe></iframe>", "captcha"),
    ],
)
def test_active_auth_challenge_stops_processing(browser: Browser, html: str, code: str) -> None:
    page = page_at(browser, "seek", html)
    try:
        with pytest.raises(SyncFailure) as raised:
            platform.validate_history(page, "seek")
        assert raised.value.code == code
    finally:
        page.close()


def test_empty_history_is_explicit_and_unparsed_markup_is_not_empty(browser: Browser) -> None:
    page = page_at(browser, "indeed", "<h1>My jobs</h1><p>No applications yet</p>")
    try:
        assert platform.explicitly_empty(page, "indeed")
        page.set_content("<h1>Applications</h1><p>Unexpected new provider layout</p>")
        assert not platform.explicitly_empty(page, "indeed")
        platform.install_reader(page, "indeed")
        with pytest.raises(Error, match="No supported visible"):
            platform.capture(page, 0)
    finally:
        page.close()


def test_next_page_waits_for_ajax_content_before_capture(browser: Browser) -> None:
    page = page_at(
        browser,
        "seek",
        '<article data-application-record><span data-field="title">First role</span></article>'
        "<button onclick=\"setTimeout(() => document.querySelector('article span').textContent = 'Second role', 100)\">Next</button>",
    )
    try:
        platform.install_reader(page, "seek")
        assert platform.capture(page, 0)["events"][0]["raw_metadata"]["title"] == "First role"
        assert platform.next_page(page)
        assert platform.capture(page, 0)["events"][0]["raw_metadata"]["title"] == "Second role"
    finally:
        page.close()


def test_next_page_never_navigates_away_from_history(browser: Browser) -> None:
    page = page_at(browser, "seek", '<a href="https://au.seek.com/jobs">Next</a>')
    try:
        with pytest.raises(SyncFailure) as raised:
            platform.next_page(page)
        assert raised.value.code == "markup_changed"
    finally:
        page.close()


def test_profiles_outside_checkout_are_private_and_source_paths_are_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(settings, "sync_browser_path", str(tmp_path / "profiles"))
    profile = platform.profile_directory("seek")
    assert profile.is_dir() and profile.parent == tmp_path / "profiles"
    monkeypatch.setattr(
        settings, "sync_browser_path", str(platform.adapter_directory().parent / "profiles")
    )
    with pytest.raises(SyncFailure):
        platform.profile_directory("seek")
