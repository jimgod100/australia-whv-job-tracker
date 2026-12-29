"""One local interactive browser at a time, isolated from ongoing provider checks."""

import subprocess
import sys
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import now
from app.services.sync_scheduler import utc
from app.services.sync_storage import remove_control
from app.sync_models import AUTH_ACTIVE, SyncAuthSession


class AuthBrowserManager:
    def __init__(self, launcher: Callable[..., subprocess.Popen] = subprocess.Popen) -> None:
        self.launcher = launcher
        self.process: subprocess.Popen | None = None
        self.identifier: str | None = None

    def pump(self, db: Session) -> None:
        if self.process:
            if self.process.poll() is None:
                return
            session = db.get(SyncAuthSession, self.identifier)
            if session and session.status in AUTH_ACTIVE:
                session.status, session.error_code = "failed", "authentication_interrupted"
                remove_control(session.id)
                db.commit()
            self.process, self.identifier = None, None
        active = db.scalars(
            select(SyncAuthSession)
            .where(SyncAuthSession.status.in_(AUTH_ACTIVE))
            .order_by(SyncAuthSession.created_at)
        ).all()
        for session in active:
            if utc(session.expires_at) <= now():
                session.status = "expired"
                remove_control(session.id)
                continue
            if session.status != "queued":
                # A worker restart closes its browser; never assert that stale GUI state is live.
                session.status, session.error_code = "failed", "authentication_interrupted"
                remove_control(session.id)
                continue
            session.status = "starting"
            db.commit()
            self.identifier = session.id
            try:
                self.process = self.launcher(
                    [sys.executable, "-m", "app.sync_auth", session.id],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except OSError:
                session.status, session.error_code = "failed", "unavailable"
                db.commit()
            break
        db.commit()

    def close(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
