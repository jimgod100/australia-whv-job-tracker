from collections.abc import Generator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Error, sync_playwright

from app.config import settings
from app.services.sync_scheduler import SyncFailure
from app.sync_auth import verify_history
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


@pytest.mark.parametrize("provider", ["seek", "indeed", "backpacker_jobboard"])
def test_authentication_waits_for_initial_history_render(browser: Browser, provider: str) -> None:
    page = browser.new_page()
    html = (
        "<h1>Loading applications</h1><script>setTimeout(() => {"
        "document.body.innerHTML = `<article data-application-record>"
        '<span data-field="title">Delayed fixture</span></article>`;}, 300)</script>'
    )
    page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=html))
    try:
        verify_history(page, provider)
        assert platform.capture(page, provider, 0)["visible_record_count"] == 1
    finally:
        page.close()


@pytest.mark.parametrize(
    ("content", "outcome"),
    [
        ("<p>No applications yet</p>", "empty"),
        ("<h1>Verify you are human</h1>", "captcha"),
        (
            "<h1>Sorry, you have been blocked</h1><p>You are unable to access seek.com</p>",
            "provider_blocked",
        ),
        ('<input type="password">', "session_expired"),
    ],
)
def test_delayed_empty_or_auth_state_is_not_a_parser_failure(
    browser: Browser, content: str, outcome: str
) -> None:
    page = page_at(browser, "seek", "<p>Loading</p>")
    try:
        page.evaluate("html => setTimeout(() => document.body.innerHTML = html, 100)", content)
        if outcome == "empty":
            assert not platform.history_ready(page, "seek", timeout_ms=1000)
        else:
            with pytest.raises(SyncFailure) as raised:
                platform.history_ready(page, "seek", timeout_ms=1000)
            assert raised.value.code == outcome
    finally:
        page.close()


def test_unknown_initial_markup_has_a_bounded_failure(browser: Browser) -> None:
    page = page_at(browser, "seek", "<p>Unsupported new layout</p>")
    try:
        with pytest.raises(SyncFailure) as raised:
            platform.history_ready(page, "seek", timeout_ms=50)
        assert raised.value.code == "markup_changed"
    finally:
        page.close()


@pytest.mark.parametrize("provider", ["seek", "indeed", "backpacker_jobboard"])
@pytest.mark.parametrize(
    "policy",
    [
        "default-src 'self'; script-src 'none'",
        "script-src 'nonce-fixture'; require-trusted-types-for 'script'",
        "script-src 'self'; require-trusted-types-for 'script'",
    ],
)
def test_authentication_history_reader_preserves_strict_page_security(
    browser: Browser, provider: str, policy: str
) -> None:
    page = browser.new_page()
    html = (
        '<article data-application-record><span data-field="title">Fixture role</span>'
        '<span data-field="company">Fixture company</span></article>'
        '<article data-application-record hidden><span data-field="title">Hidden secret</span></article>'
    )
    page.route(
        "**/*",
        lambda route: route.fulfill(
            content_type="text/html", body=html, headers={"Content-Security-Policy": policy}
        ),
    )
    try:
        page.goto(platform.HISTORY_URLS[provider])
        scripts_before = page.locator("script").count()
        verify_history(page, provider)
        first = platform.capture(page, provider, 0)
        assert len(first["events"]) == first["visible_record_count"] == 1
        assert first["events"][0]["raw_metadata"]["title"] == "Fixture role"
        assert first == platform.capture(page, provider, 0)
        assert "Hidden secret" not in str(first)
        assert page.locator("script").count() == scripts_before
        assert page.evaluate(
            "() => !('whvAdapterRegistry' in globalThis) && !('whvCapture' in globalThis)"
        )
        with pytest.raises(Error, match="Content Security Policy|TrustedScript"):
            page.add_script_tag(content="globalThis.unsafeFixtureScript = true")
        assert page.evaluate("() => !('unsafeFixtureScript' in globalThis)")
    finally:
        page.close()


def test_reader_does_not_replace_or_append_to_existing_page_globals(browser: Browser) -> None:
    page = page_at(
        browser,
        "seek",
        '<article data-application-record><span data-field="title">Fixture role</span></article>',
    )
    try:
        page.evaluate(
            "() => {globalThis.whvAdapterRegistry = Object.freeze([{provider:'site-owned'}]);"
            "globalThis.whvCapture = 'site-owned';}"
        )
        first = platform.capture(page, "seek", 0)
        assert first == platform.capture(page, "seek", 0)
        assert first["events"][0]["raw_metadata"]["title"] == "Fixture role"
        assert page.evaluate("() => globalThis.whvAdapterRegistry") == [{"provider": "site-owned"}]
        assert page.evaluate("() => globalThis.whvCapture") == "site-owned"
        assert page.locator("script").count() == 0
    finally:
        page.close()


def test_backpacker_real_table_shape_excludes_cover_letter_and_preserves_status(
    browser: Browser,
) -> None:
    html = '<table id="manage-applications"><tr><th>Application</th><th>Job</th><th>Cover letter</th></tr>'
    for index, status in enumerate(("Sent", "Viewed", "Deleted")):
        html += f"<tr><td>Status: {status}<br>Date: 21/09/2026 10:22<br>Application ID: {index + 100}</td><td>Job title: Fictional Role {index}<br>Job status: Paused<br>Job ID: {index + 200}</td><td>PRIVATE COVER LETTER MUST NOT CAPTURE</td></tr>"
    page = page_at(browser, "backpacker_jobboard", html + "</table>")
    try:
        platform.validate_history(page, "backpacker_jobboard")
        first = platform.capture(page, "backpacker_jobboard", 0)
        assert first == platform.capture(page, "backpacker_jobboard", 0)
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
        first, second = platform.capture(page, "seek", 0), platform.capture(page, "seek", 100)
        assert first["visible_record_count"] == second["visible_record_count"] == 105
        assert len(first["events"]) == 100 and len(second["events"]) == 5
        assert platform.capture(page, "seek", 200)["events"] == []
        with pytest.raises(Error, match="at most 100"):
            platform.capture(page, "seek", None)
    finally:
        page.close()


@pytest.mark.parametrize(
    ("html", "code"),
    [
        ('<input type="password">', "session_expired"),
        ("<h1>Verify you are human</h1>", "captcha"),
        ("<h1>Performing security verification</h1><iframe></iframe>", "captcha"),
        (
            "<h1>Sorry, you have been blocked</h1><p>You are unable to access seek.com</p>",
            "provider_blocked",
        ),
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


def test_security_block_wording_inside_record_is_not_a_provider_refusal(browser: Browser) -> None:
    page = page_at(
        browser,
        "seek",
        '<article data-application-record><span data-field="title">Security support</span>'
        "<p>Example error: Sorry, you have been blocked. You are unable to access a service.</p>"
        "<h1 hidden>Sorry, you have been blocked</h1></article>",
    )
    try:
        platform.validate_history(page, "seek")
        assert platform.history_ready(page, "seek")
    finally:
        page.close()


def test_empty_history_is_explicit_and_unparsed_markup_is_not_empty(browser: Browser) -> None:
    page = page_at(browser, "indeed", "<h1>My jobs</h1><p>No applications yet</p>")
    try:
        assert platform.explicitly_empty(page, "indeed")
        page.set_content("<h1>Applications</h1><p>Unexpected new provider layout</p>")
        assert not platform.explicitly_empty(page, "indeed")
        with pytest.raises(Error, match="No supported visible"):
            platform.capture(page, "indeed", 0)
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
        assert (
            platform.capture(page, "seek", 0)["events"][0]["raw_metadata"]["title"] == "First role"
        )
        assert platform.next_page(page)
        assert (
            platform.capture(page, "seek", 0)["events"][0]["raw_metadata"]["title"] == "Second role"
        )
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
