from datetime import timedelta
from urllib.parse import urlencode, urlsplit
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import select, text
from starlette.responses import Response

from app.config import settings
from app.evidence_api import DB
from app.models import now
from app.services.sync_scheduler import ERRORS, SyncProvider, ensure_sources, utc
from app.services.sync_storage import read_control
from app.sync_models import AUTH_ACTIVE, SyncAuthSession, SyncSourceState

router = APIRouter(prefix="/sync", tags=["Local browser authentication"])


@router.post("/sources/{provider}/authenticate", status_code=202)
def request_authentication(provider: SyncProvider, db: DB) -> dict:
    if settings.deployment_mode != "local" or provider == "gmail":
        raise HTTPException(
            422, "Platform browser authentication is local only; Gmail uses read-only OAuth"
        )
    ensure_sources(db)
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(824726191)"))
    source = db.get(SyncSourceState, provider)
    assert source is not None
    if source.collector == "ordinary_chrome":
        raise HTTPException(
            409, "Sign in using ordinary Chrome, then reconnect this provider in the extension"
        )
    if source.lease_expires_at and utc(source.lease_expires_at) > now():
        raise HTTPException(409, "A provider check is running; retry after it finishes")
    active = db.scalar(
        select(SyncAuthSession).where(
            SyncAuthSession.status.in_(AUTH_ACTIVE), SyncAuthSession.expires_at > now()
        )
    )
    if active:
        if active.provider == provider:
            return {"id": active.id, "status": active.status}
        raise HTTPException(
            409, "Finish the open authentication browser before connecting another provider"
        )
    session = SyncAuthSession(
        provider=provider, expires_at=now() + timedelta(minutes=settings.sync_auth_timeout_minutes)
    )
    db.add(session)
    source.requires_reauthentication = True
    source.auth_status = "login_required"
    db.commit()
    db.refresh(session)
    return {"id": session.id, "status": session.status}


@router.get("/authentication/{identifier}")
def authentication_status(identifier: UUID, db: DB, response: Response) -> dict:
    session = db.get(SyncAuthSession, str(identifier))
    if session is None:
        raise HTTPException(404, "Authentication session not found")
    response.headers["Cache-Control"] = "no-store"
    viewer = None
    if session.status in {"awaiting_user", "validating"} and utc(session.expires_at) > now():
        control = read_control(session.id)
        if control.get("password"):
            parsed = urlsplit(settings.sync_auth_viewer_url)
            if (
                parsed.scheme != "http"
                or parsed.hostname not in {"localhost", "127.0.0.1"}
                or parsed.username
                or parsed.password
                or parsed.fragment
                or parsed.query
            ):
                raise HTTPException(503, "Authentication viewer must use a local loopback URL")
            # Fragment is not sent in HTTP requests/access logs. Password expires with the browser.
            viewer = (
                settings.sync_auth_viewer_url
                + "#"
                + urlencode(
                    {"autoconnect": "true", "scale": "true", "password": control["password"]}
                )
            )
    return {
        "id": session.id,
        "provider": session.provider,
        "status": session.status,
        "expires_at": session.expires_at.isoformat(),
        "viewer_url": viewer,
        "error_message": ERRORS.get(session.error_code or ""),
    }


@router.get("/authentication-current")
def current_authentication(db: DB, response: Response) -> dict:
    session = db.scalar(
        select(SyncAuthSession).order_by(SyncAuthSession.created_at.desc()).limit(1)
    )
    return authentication_status(UUID(session.id), db, response) if session else {"status": "none"}


@router.post("/authentication/{identifier}/verify", status_code=202)
def verify_authentication(identifier: UUID, db: DB) -> dict:
    session = db.get(SyncAuthSession, str(identifier))
    if session is None or session.status != "awaiting_user" or utc(session.expires_at) <= now():
        raise HTTPException(409, "No active browser is ready for verification")
    session.status = "validating"
    session.error_code = None
    db.commit()
    return {"status": session.status}


@router.post("/authentication/{identifier}/cancel", status_code=202)
def cancel_authentication(identifier: UUID, db: DB) -> dict:
    session = db.get(SyncAuthSession, str(identifier))
    if session is None:
        raise HTTPException(404, "Authentication session not found")
    if session.status in AUTH_ACTIVE:
        session.status = "cancelled"
        db.commit()
    return {"status": session.status}
