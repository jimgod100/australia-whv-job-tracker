"""Local native-message ingestion. Captures stage evidence; they cannot approve it."""

import hashlib
import json
import sys
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import Field, model_validator
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.evidence_schemas import ExternalEventInput
from app.models import now
from app.schemas import InputModel
from app.services.application_evidence import stage_event
from app.services.sync_scheduler import ensure_sources
from app.sync_models import SyncRun, SyncRunEvidence

MAX_BYTES = 700_000
HISTORY_URLS = {
    "seek": "https://au.seek.com/my-activity/applied-jobs",
    "indeed": "https://myjobs.indeed.com/",
    "backpacker_jobboard": "https://www.backpackerjobboard.com.au/applications/",
}


class BrowserCapture(InputModel):
    version: Literal[1]
    capture_id: UUID
    provider: Literal["seek", "indeed", "backpacker_jobboard"]
    page_url: str = Field(max_length=2048)
    captured_at: datetime
    events: list[ExternalEventInput] = Field(max_length=100)
    explicitly_empty: bool = False

    @model_validator(mode="after")
    def bounded_history_capture(self) -> "BrowserCapture":
        actual, expected = urlsplit(self.page_url), urlsplit(HISTORY_URLS[self.provider])
        if (
            actual.scheme != "https"
            or actual.hostname != expected.hostname
            or actual.path.rstrip("/") != expected.path.rstrip("/")
            or actual.username
            or actual.password
            or actual.port not in {None, 443}
            or actual.query
            or actual.fragment
        ):
            raise ValueError("Only the fixed provider application-history URL is supported")
        if self.captured_at.utcoffset() is None or self.captured_at > now():
            raise ValueError("Capture time must be timezone-aware and not in the future")
        if bool(self.events) == self.explicitly_empty:
            raise ValueError("An empty capture requires an explicit empty-history observation")
        identifiers = set()
        for event in self.events:
            if (
                event.provider != self.provider
                or event.direction != "platform"
                or event.source_type not in {"platform_status", "platform_application", "rejection"}
                or event.provider_event_id in identifiers
            ):
                raise ValueError("Capture contains inconsistent or repeated provider evidence")
            identifiers.add(event.provider_event_id)
        return self


def stage_capture(db: Session, capture: BrowserCapture) -> dict:
    """Atomic replay-safe transport audit, without changing provider authentication health."""
    if settings.deployment_mode != "local":
        raise ValueError("Browser bridge is local only")
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(824726190)"))
    # Keep receipts from before explicit empty-history support replay-compatible.
    digest = hashlib.sha256(
        capture.model_dump_json(
            exclude={"explicitly_empty"} if not capture.explicitly_empty else None
        ).encode()
    ).hexdigest()
    previous = db.scalar(
        select(SyncRun).where(
            SyncRun.kind == "browser_capture",
            SyncRun.cursor["browser_capture_id"].as_string() == str(capture.capture_id),
        )
    )
    if previous:
        if previous.cursor.get("sha256") != digest:
            raise ValueError("Capture identity was reused with different content")
        return {"ok": True, "created": 0, "duplicates": len(capture.events), "replayed": True}
    ensure_sources(db)
    run = SyncRun(
        provider=capture.provider,
        kind="browser_capture",
        status="completed",
        started_at=now(),
        finished_at=now(),
        cursor={
            "collector": "native_browser_capture_v1",
            "browser_capture_id": str(capture.capture_id),
            "page_url": capture.page_url,
            "captured_at": capture.captured_at.isoformat(),
            "sha256": digest,
        },
    )
    db.add(run)
    db.flush()
    created = 0
    for observation in capture.events:
        event, fresh = stage_event(db, observation)
        if fresh:
            event.captured_at = capture.captured_at
        created += int(fresh)
        db.add(SyncRunEvidence(run_id=run.id, external_event_id=event.id, connector_verified=False))
    run.counts = {
        "seen": len(capture.events),
        "created": created,
        "duplicates": len(capture.events) - created,
    }
    db.flush()
    return {
        "ok": True,
        "created": created,
        "duplicates": len(capture.events) - created,
        "replayed": False,
    }


def main() -> None:
    try:
        content = sys.stdin.buffer.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise ValueError("Capture exceeds the size limit")
        capture = BrowserCapture.model_validate_json(content)
        with SessionLocal.begin() as db:
            result = stage_capture(db, capture)
    except (ValueError, SQLAlchemyError):
        # Validation and database exceptions can include private input; never echo them.
        print(json.dumps({"ok": False, "error": "Browser capture rejected; no records imported"}))
        raise SystemExit(1) from None
    print(json.dumps(result))


if __name__ == "__main__":
    main()
