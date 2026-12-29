"""Operational synchronization state, containing no credentials or browser session data."""

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models import now, uid

AUTH_ACTIVE = ("queued", "starting", "awaiting_user", "validating")


class SyncSourceState(Base):
    __tablename__ = "sync_source_states"
    provider: Mapped[str] = mapped_column(String(30), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    collector: Mapped[str] = mapped_column(
        String(30), default="owned_browser", server_default="owned_browser"
    )
    collector_last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    auth_status: Mapped[str] = mapped_column(String(30), default="disabled")
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    records_seen: Mapped[int] = mapped_column(default=0)
    records_created: Mapped[int] = mapped_column(default=0)
    records_updated: Mapped[int] = mapped_column(default=0)
    last_error_code: Mapped[str | None] = mapped_column(String(50))
    last_error_message: Mapped[str | None] = mapped_column(Text)
    consecutive_failures: Mapped[int] = mapped_column(default=0)
    requires_reauthentication: Mapped[bool] = mapped_column(Boolean, default=False)
    lease_owner: Mapped[str | None] = mapped_column(String(36))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class SyncRun(Base):
    __tablename__ = "sync_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    provider: Mapped[str] = mapped_column(ForeignKey("sync_source_states.provider"), index=True)
    kind: Mapped[str] = mapped_column(String(20), default="scheduled")
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    since: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    counts: Mapped[dict] = mapped_column(JSON, default=dict)
    cursor: Mapped[dict] = mapped_column(JSON, default=dict)
    error_code: Mapped[str | None] = mapped_column(String(50))
    error_message: Mapped[str | None] = mapped_column(Text)


class SyncWorkerHeartbeat(Base):
    __tablename__ = "sync_worker_heartbeats"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class SyncRunEvidence(Base):
    __tablename__ = "sync_run_evidence"
    run_id: Mapped[str] = mapped_column(ForeignKey("sync_runs.id"), primary_key=True)
    external_event_id: Mapped[str] = mapped_column(
        ForeignKey("external_application_events.id"), primary_key=True, index=True
    )
    job_created: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    lifecycle_linked: Mapped[bool] = mapped_column(Boolean, default=False)
    connector_verified: Mapped[bool] = mapped_column(Boolean, default=False)


class SyncAuthSession(Base):
    __tablename__ = "sync_auth_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    provider: Mapped[str] = mapped_column(ForeignKey("sync_source_states.provider"))
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(50))
