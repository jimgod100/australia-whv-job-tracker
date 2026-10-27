"""Bounded application-history navigation in a dedicated user-owned local profile."""

import re
from functools import lru_cache
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import Error as BrowserError
from playwright.sync_api import Page, sync_playwright
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import settings
from app.evidence_schemas import ExternalEventInput
from app.services.sync_scheduler import SyncFailure
from app.services.sync_storage import private_directory
from app.sync_connectors.base import ProviderPage
from app.sync_models import SyncRun

HISTORY_URLS = {
    "seek": "https://au.seek.com/my-activity/applied-jobs",
    "indeed": "https://myjobs.indeed.com/",
    "backpacker_jobboard": "https://www.backpackerjobboard.com.au/applications/",
}
ADAPTER_NAMES = {"seek": "seek", "indeed": "indeed", "backpacker_jobboard": "backpacker"}


def profile_directory(provider: str) -> Path:
    if provider not in HISTORY_URLS:
        raise SyncFailure("unavailable")
    root = private_directory(Path(settings.sync_browser_path))
    return private_directory(root / provider)


def adapter_directory() -> Path:
    repo = Path(__file__).resolve().parents[3]
    return repo / "extension"


@lru_cache(maxsize=4)
def reader_source(provider: str) -> str:
    """Read repository-owned adapters in a local scope, without script elements.

    The page's CSP/Trusted Types and global variables are left intact. The
    scoped registry is rebuilt per capture and reads only rendered DOM fields.
    """
    if provider not in ADAPTER_NAMES:
        raise SyncFailure("unavailable")
    adapters = adapter_directory()
    adapter = (adapters / "adapters" / f"{ADAPTER_NAMES[provider]}.js").read_text(encoding="utf-8")
    reader = (adapters / "capture.js").read_text(encoding="utf-8")
    return (
        "async offset => { const scoped = { crypto: globalThis.crypto }; "
        "return await (async globalThis => {\n"
        + adapter
        + "\n"
        + reader
        + "\nreturn await globalThis.whvCapture(document, location.href, false, offset);"
        "\n})(scoped); }"
    )


def capture(page: Page, provider: str, offset: int | None) -> dict:
    return page.evaluate(reader_source(provider), offset)


def explicitly_empty(page: Page, provider: str) -> bool:
    """Accept only an explicit empty-history message; an unparsed page is never empty."""
    validate_history(page, provider)
    text = page.locator("body").inner_text(timeout=10000)
    return bool(
        re.search(
            r"\b(?:you (?:haven't|have not) applied|no (?:job )?applications(?: yet| found)?|you have no applications)\b",
            text,
            re.IGNORECASE,
        )
    )


def history_ready(page: Page, provider: str, *, timeout_ms: int = 10000) -> bool:
    """Wait for rendered history or an explicit empty state, never for network idle.

    Initial SPA redirects and challenges may arrive after DOMContentLoaded.
    Revalidate each attempt and retry only the reader's empty-DOM error.
    """
    deadline = monotonic() + timeout_ms / 1000
    applied_tab_selected = False
    while True:
        validate_history(page, provider)
        if provider == "indeed" and not applied_tab_selected:
            tab = page.get_by_role("tab", name="Applied", exact=True)
            if tab.count() == 1 and tab.is_visible():
                tab.click(timeout=1000)
                applied_tab_selected = True
        if explicitly_empty(page, provider):
            return False
        try:
            capture(page, provider, 0)
            return True
        except BrowserError as error:
            if "No supported visible application records" not in str(error):
                raise
            if monotonic() >= deadline:
                raise SyncFailure("markup_changed") from None
        page.wait_for_timeout(min(250, max(1, int((deadline - monotonic()) * 1000))))


def next_page(page: Page) -> bool:
    controls = page.get_by_role("link", name=re.compile(r"^(next|next page)$", re.IGNORECASE))
    if controls.count() == 0:
        controls = page.get_by_role("button", name=re.compile(r"^(next|next page)$", re.IGNORECASE))
    visible = [
        controls.nth(index)
        for index in range(controls.count())
        if controls.nth(index).is_visible() and controls.nth(index).is_enabled()
    ]
    if not visible:
        return False
    if len(visible) != 1:
        raise SyncFailure("markup_changed")
    href = visible[0].get_attribute("href")
    if href:
        from urllib.parse import urljoin

        target = urlsplit(urljoin(page.url, href))
        current = urlsplit(page.url)
        if target.hostname != current.hostname or target.path != current.path:
            raise SyncFailure("markup_changed")
    previous = page.locator("body").inner_text(timeout=10000)
    visible[0].click(timeout=10000)
    page.wait_for_load_state("domcontentloaded", timeout=10000)
    # AJAX pagination can keep the same URL and already-loaded document.
    page.wait_for_function(
        "previous => document.body.innerText !== previous", arg=previous, timeout=10000
    )
    return True


def load_visible_history(page: Page, provider: str) -> bool:
    """Scroll only the history page; return False when the bounded scroll ceiling is hit."""
    if not history_ready(page, provider):
        raise SyncFailure("markup_changed")
    previous = -1
    stable = 0
    for _ in range(20):
        observed = capture(page, provider, 0)["visible_record_count"]
        if observed == previous:
            stable += 1
            if stable >= 2:
                return True
        else:
            stable = 0
        previous = observed
        page.mouse.wheel(0, 900)
        # The wait is bounded to allow lazy-loaded history cards; never scroll a public feed.
        page.wait_for_timeout(300)
        validate_history(page, provider)
    return False


def validate_history(page: Page, provider: str) -> None:
    current, expected = urlsplit(page.url), urlsplit(HISTORY_URLS[provider])
    if current.hostname != expected.hostname or current.path.rstrip("/") != expected.path.rstrip(
        "/"
    ):
        raise SyncFailure("login_required")
    # An invisible provider reCAPTCHA widget is not an active challenge.
    password = page.locator('input[type="password"]')
    if any(password.nth(index).is_visible() for index in range(password.count())):
        raise SyncFailure("session_expired")
    text = page.locator("body").inner_text(timeout=10000)
    headings = page.get_by_role("heading", name="Sorry, you have been blocked", exact=True)
    if "you are unable to access" in text.casefold() and any(
        headings.nth(index).is_visible() for index in range(headings.count())
    ):
        raise SyncFailure("provider_blocked")
    if any(
        marker in text.casefold()
        for marker in (
            "verify you are human",
            "performing security verification",
            "verifying you are human",
            "checking your browser",
            "unusual traffic",
            "complete the captcha",
        )
    ):
        raise SyncFailure("captcha")


def collect_page(_db: Session, run: SyncRun) -> ProviderPage:
    if run.provider not in HISTORY_URLS:
        raise SyncFailure("unavailable")
    profile = profile_directory(run.provider)
    try:
        with sync_playwright() as engine:
            context = engine.chromium.launch_persistent_context(
                user_data_dir=str(profile),
                headless=True,
                viewport={"width": 1280, "height": 900},
                accept_downloads=False,
                args=["--disable-save-password-bubble"],
                timeout=30000,
            )
            try:
                page = context.pages[0] if context.pages else context.new_page()
                page.goto(HISTORY_URLS[run.provider], wait_until="domcontentloaded", timeout=30000)
                if not history_ready(page, run.provider):
                    return ProviderPage()
                page_number = int(run.cursor.get("page_number", 0))
                if page_number > 20:
                    raise SyncFailure("parsing_failure")
                for _ in range(page_number):
                    if not next_page(page):
                        raise SyncFailure("markup_changed")
                    validate_history(page, run.provider)
                scroll_complete = load_visible_history(page, run.provider)
                offset = int(run.cursor.get("offset", 0))
                payload = capture(page, run.provider, offset)
                # A final empty batch is valid only when the offset is beyond parsed records.
                if not payload["events"] and offset < payload["visible_record_count"]:
                    raise SyncFailure("parsing_failure")
                events = [ExternalEventInput.model_validate(item) for item in payload["events"]]
                budget = int(run.cursor.get("max_records", 500))
                remaining = max(0, budget - run.counts.get("seen", 0))
                truncated = len(events) > remaining
                events = events[:remaining]
                next_cursor = None
                if not truncated and len(events) < remaining:
                    next_cursor = {
                        "max_records": budget,
                        "page_number": page_number,
                        "offset": offset + 100,
                    }
                    if offset + 100 >= payload["visible_record_count"]:
                        if next_page(page):
                            next_cursor.update(page_number=page_number + 1, offset=0)
                        else:
                            next_cursor = None
                elif len(events) == remaining:
                    truncated = offset + len(events) < payload["visible_record_count"] or next_page(
                        page
                    )
                if page_number >= 20 or not scroll_complete:
                    truncated = True
                    next_cursor = None
                return ProviderPage(
                    events=events,
                    cursor=next_cursor,
                    extra_counts={"limit_reached": int(truncated)},
                )
            finally:
                context.close()
    except SyncFailure:
        raise
    except ValidationError:
        raise SyncFailure("parsing_failure") from None
    except BrowserError as error:
        # Classify safely without storing/printing URLs, page HTML or session information.
        if "No supported visible application records" in str(error):
            raise SyncFailure("markup_changed") from None
        if "Singleton" in str(error) or "profile is already in use" in str(error):
            raise SyncFailure("provider_busy") from None
        raise SyncFailure("network_unavailable") from None
