import secrets
from datetime import date

from fastapi import APIRouter, Request, Response
from pydantic import Field
from sqlalchemy import select

from app.config import settings
from app.evidence_api import DB
from app.models import now
from app.schemas import InputModel
from app.services.gmail_adapter import (
    DEFAULT_QUERY,
    SCOPE,
    disconnect,
    finish_oauth,
    start_oauth,
    sync_page,
)
from app.services.gmail_storage import GmailStorage
from app.sync_models import SyncSourceState

router = APIRouter(prefix="/gmail", tags=["Gmail read-only integration"])
COOKIE = "whv_gmail_oauth"


class CallbackInput(InputModel):
    code: str = Field(min_length=1, max_length=4096)
    state: str = Field(min_length=1, max_length=100)


class SyncInput(InputModel):
    since: date | None = None
    query: str = Field(default=DEFAULT_QUERY, min_length=1, max_length=500)


@router.get("/status")
def status(db: DB) -> dict:
    if not settings.gmail_enabled:
        return {"enabled": False, "connected": False, "scope": SCOPE}
    storage = GmailStorage()
    value = storage.load()
    source = db.get(SyncSourceState, "gmail")
    return {
        "enabled": True,
        "connected": bool(value.get("tokens"))
        and not (source and source.requires_reauthentication),
        "scope": SCOPE,
        "last_successful_sync": value.get("last_successful_sync"),
        "has_more": bool(value.get("pending_sync")),
        "pending_query": value.get("pending_sync", {}).get("user_query"),
    }


@router.post("/oauth/start")
def connect(response: Response) -> dict:
    storage = GmailStorage()
    nonce = secrets.token_urlsafe(32)
    with storage.lock():
        url = start_oauth(storage, nonce)
    response.set_cookie(
        COOKIE,
        nonce,
        max_age=600,
        httponly=True,
        samesite="lax",
        secure=settings.gmail_redirect_uri.startswith("https:"),
        path="/api/gmail",
    )
    return {"authorization_url": url}


@router.post("/oauth/callback")
def callback(data: CallbackInput, request: Request, response: Response, db: DB) -> dict:
    storage = GmailStorage()
    with storage.lock():
        finish_oauth(storage, data.code, data.state, request.cookies.get(COOKIE, ""))
        source = db.scalar(
            select(SyncSourceState).where(SyncSourceState.provider == "gmail").with_for_update()
        )
        if source is not None:
            source.requires_reauthentication = False
            source.auth_status = "connected" if source.enabled else "disabled"
            source.last_error_code = source.last_error_message = None
            source.consecutive_failures = 0
            source.next_run_at = now() if source.enabled else None
            db.commit()
    response.delete_cookie(COOKIE, path="/api/gmail")
    return {"connected": True}


@router.post("/sync")
def sync(data: SyncInput, db: DB) -> dict:
    storage = GmailStorage()
    with storage.lock():
        return sync_page(db, storage, data.since, data.query)


@router.post("/disconnect")
def remove_connection() -> dict:
    storage = GmailStorage()
    with storage.lock():
        revoked = disconnect(storage)
    return {"connected": False, "revoked": revoked, "evidence_retained": True}
