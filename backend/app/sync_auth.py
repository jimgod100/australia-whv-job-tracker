"""Interactive authentication only. Never enters credentials or handles CAPTCHA/MFA."""

import argparse
import signal
from uuid import UUID

from playwright.sync_api import Error as BrowserError
from playwright.sync_api import Page, sync_playwright

from app.database import SessionLocal
from app.models import now
from app.services.sync_display import disable_password_storage, interactive_display
from app.services.sync_scheduler import SyncFailure, utc
from app.sync_connectors.platform import (
    HISTORY_URLS,
    capture,
    explicitly_empty,
    install_reader,
    profile_directory,
    validate_history,
)
from app.sync_models import SyncAuthSession, SyncSourceState


def verify_history(page: Page, provider: str) -> None:
    page.goto(HISTORY_URLS[provider], wait_until="domcontentloaded", timeout=30000)
    validate_history(page, provider)
    if provider == "indeed":
        tab = page.get_by_role("tab", name="Applied", exact=True)
        if tab.count() == 1:
            tab.click(timeout=10000)
    if not explicitly_empty(page, provider):
        install_reader(page, provider)
        capture(page, 0)  # Readability check only; authentication does not import evidence.


def authenticate(identifier: str) -> None:
    with SessionLocal() as db:
        session = db.get(SyncAuthSession, identifier)
        if session is None or utc(session.expires_at) <= now() or session.status != "starting":
            return
        provider = session.provider
    profile = profile_directory(provider)
    disable_password_storage(profile)
    verified = False
    try:
        with interactive_display(identifier), sync_playwright() as engine:
            context = engine.chromium.launch_persistent_context(
                str(profile),
                headless=False,
                viewport={"width": 1280, "height": 900},
                accept_downloads=False,
                args=["--disable-save-password-bubble"],
                timeout=30000,
            )
            try:
                page = context.pages[0] if context.pages else context.new_page()
                try:
                    page.goto(HISTORY_URLS[provider], wait_until="domcontentloaded", timeout=30000)
                except BrowserError:
                    pass  # Keep the visible browser available; user can inspect/retry the page.
                with SessionLocal() as db:
                    session = db.get(SyncAuthSession, identifier)
                    assert session is not None
                    if session.status == "cancelled":
                        return
                    session.status = "awaiting_user"
                    db.commit()
                while context.pages:
                    with SessionLocal() as db:
                        session = db.get(SyncAuthSession, identifier)
                        assert session is not None
                        if utc(session.expires_at) <= now():
                            session.status = "expired"
                            db.commit()
                            return
                        if session.status == "cancelled":
                            return
                        if session.status == "validating":
                            try:
                                verify_history(page, provider)
                            except (SyncFailure, BrowserError) as error:
                                session.status = "awaiting_user"
                                session.error_code = (
                                    error.code
                                    if isinstance(error, SyncFailure)
                                    else "markup_changed"
                                )
                                db.commit()
                            else:
                                verified = True
                                break
                    # Let Playwright process window-close events while the user interacts.
                    page.wait_for_timeout(1000)
            finally:
                context.close()  # Flush this same persistent profile for later headless checks.
        if verified:
            with SessionLocal() as db:
                session = db.get(SyncAuthSession, identifier)
                source = db.get(SyncSourceState, provider)
                assert session is not None and source is not None
                if session.status == "cancelled":
                    return
                session.status = "completed"
                source.requires_reauthentication = False
                source.auth_status = "connected" if source.enabled else "disabled"
                source.last_error_code = source.last_error_message = None
                source.consecutive_failures = 0
                source.next_run_at = now()
                db.commit()
    except (SyncFailure, BrowserError, OSError, ValueError):
        with SessionLocal() as db:
            session = db.get(SyncAuthSession, identifier)
            if session and session.status not in {"completed", "cancelled", "expired"}:
                session.status, session.error_code = "failed", "authentication_interrupted"
                db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Open a bounded local browser for interactive sign-in"
    )
    parser.add_argument("identifier", type=UUID)
    options = parser.parse_args()

    def stop(_signal: int, _frame: object) -> None:
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    authenticate(str(options.identifier))


if __name__ == "__main__":
    main()
