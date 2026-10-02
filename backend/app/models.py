from datetime import UTC, date, datetime
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def uid() -> str:
    return str(uuid4())


def now() -> datetime:
    return datetime.now(UTC)


class ImportBatch(Base):
    __tablename__ = "import_batches"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    format: Mapped[str] = mapped_column(String(20))
    original: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ImportItem(Base):
    __tablename__ = "import_items"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    batch_id: Mapped[str] = mapped_column(ForeignKey("import_batches.id"), index=True)
    position: Mapped[int] = mapped_column()
    original: Mapped[str] = mapped_column(Text)
    extracted: Mapped[dict] = mapped_column(JSON)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"), index=True)
    revision: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    __table_args__ = (UniqueConstraint("batch_id", "position"),)


class Company(Base):
    __tablename__ = "companies"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(200), index=True)
    normalized_name: Mapped[str] = mapped_column(String(200), unique=True)
    website: Mapped[str | None] = mapped_column(Text)
    careers_url: Mapped[str | None] = mapped_column(Text)
    industry: Mapped[str | None] = mapped_column(String(100))
    location: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class JobSource(Base):
    __tablename__ = "job_sources"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(100), unique=True)


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), index=True)
    title: Mapped[str] = mapped_column(String(250), index=True)
    company: Mapped[str] = mapped_column(String(200), index=True)
    normalized_title: Mapped[str] = mapped_column(String(250), index=True)
    location: Mapped[str] = mapped_column(String(200), index=True)
    region: Mapped[str] = mapped_column(String(100), default="")
    suburb: Mapped[str | None] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(10), default="SA", index=True)
    postcode: Mapped[str | None] = mapped_column(String(4), index=True)
    country: Mapped[str] = mapped_column(String(100), default="Australia")
    source: Mapped[str] = mapped_column(String(100), default="manual", index=True)
    source_url: Mapped[str | None] = mapped_column(Text, index=True)
    external_job_id: Mapped[str | None] = mapped_column(String(200), index=True)
    employment_type: Mapped[str | None] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(100), default="Other", index=True)
    salary_text: Mapped[str | None] = mapped_column(String(200))
    salary_min: Mapped[float | None] = mapped_column(Float)
    salary_max: Mapped[float | None] = mapped_column(Float)
    salary_period: Mapped[str | None] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text, default="")
    raw_advertisement: Mapped[str] = mapped_column(Text, default="")
    date_posted: Mapped[date | None] = mapped_column(Date, index=True)
    date_discovered: Mapped[date] = mapped_column(Date, default=date.today, index=True)
    closing_date: Mapped[date | None] = mapped_column(Date)
    start_date: Mapped[date | None] = mapped_column(Date)
    accommodation_available: Mapped[bool | None] = mapped_column(Boolean)
    transport_required: Mapped[bool | None] = mapped_column(Boolean)
    own_vehicle_required: Mapped[bool | None] = mapped_column(Boolean)
    drivers_licence_required: Mapped[bool | None] = mapped_column(Boolean)
    whv_accepted: Mapped[bool | None] = mapped_column(Boolean)
    whv_evidence: Mapped[str] = mapped_column(Text, default="")
    visa_subclass: Mapped[str] = mapped_column(String(10), default="Unknown")
    specified_work_status: Mapped[str] = mapped_column(
        String(60), default="Unclear / requires verification"
    )
    specified_work_reason: Mapped[str] = mapped_column(
        Text, default="Duties, visa subclass and postcode need verification."
    )
    specified_work_source: Mapped[str] = mapped_column(Text, default="")
    assessed_at: Mapped[date | None] = mapped_column(Date)
    march_2027_suitability: Mapped[str] = mapped_column(String(30), default="Unknown")
    march_2027_reason: Mapped[str] = mapped_column(
        Text, default="No verified commencement information."
    )
    priority: Mapped[str] = mapped_column(String(10), default="Medium", index=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    merged_into_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    application: Mapped["Application"] = relationship(
        back_populates="job", uselist=False, lazy="selectin"
    )
    sources: Mapped[list["SourceEvidence"]] = relationship(lazy="selectin")
    __table_args__ = (Index("ix_jobs_company_title", "company_id", "normalized_title"),)


class SourceEvidence(Base):
    __tablename__ = "source_evidence"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("job_sources.id"))
    source: Mapped[str] = mapped_column(String(100))
    url: Mapped[str | None] = mapped_column(Text, index=True)
    canonical_url: Mapped[str | None] = mapped_column(Text, index=True)
    external_job_id: Mapped[str | None] = mapped_column(String(200))
    raw_text: Mapped[str] = mapped_column(Text, default="")
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (Index("ix_evidence_source_external", "source_id", "external_job_id"),)


class Application(Base):
    __tablename__ = "applications"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), unique=True)
    status: Mapped[str] = mapped_column(String(30), default="Not reviewed", index=True)
    applied_at: Mapped[date | None] = mapped_column(Date, index=True)
    application_method: Mapped[str | None] = mapped_column(String(100))
    resume_version: Mapped[str | None] = mapped_column(String(200))
    cover_letter_version: Mapped[str | None] = mapped_column(String(200))
    follow_up_date: Mapped[date | None] = mapped_column(Date, index=True)
    response_date: Mapped[date | None] = mapped_column(Date)
    rejection_date: Mapped[date | None] = mapped_column(Date)
    interview_date: Mapped[date | None] = mapped_column(Date)
    offer_date: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    job: Mapped[Job] = relationship(back_populates="application")
    history: Mapped[list["ApplicationEvent"]] = relationship(
        lazy="selectin", order_by="ApplicationEvent.created_at"
    )


class ApplicationEvent(Base):
    __tablename__ = "application_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    application_id: Mapped[str] = mapped_column(ForeignKey("applications.id"), index=True)
    status: Mapped[str] = mapped_column(String(30))
    changes: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Duplicate(Base):
    __tablename__ = "duplicates"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    candidate_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    reasons: Mapped[list[str]] = mapped_column(JSON)
    resolution: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("job_id", "candidate_id"),)


class DocumentVersion(Base):
    __tablename__ = "document_versions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    kind: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(200))
    filename: Mapped[str] = mapped_column(String(250))
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("kind", "name", "filename"),)


class ExternalApplicationEvent(Base):
    __tablename__ = "external_application_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    provider: Mapped[str] = mapped_column(String(30), index=True)
    provider_event_id: Mapped[str] = mapped_column(String(250))
    provider_thread_id: Mapped[str | None] = mapped_column(String(250), index=True)
    source_type: Mapped[str] = mapped_column(String(40))
    direction: Mapped[str] = mapped_column(String(20))
    source_url: Mapped[str | None] = mapped_column(Text)
    sender: Mapped[str | None] = mapped_column(String(500))
    recipients: Mapped[list[str]] = mapped_column(JSON, default=list)
    subject: Mapped[str] = mapped_column(String(500), default="")
    occurred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    raw_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    evidence_excerpt: Mapped[str] = mapped_column(Text, default="")
    matched_job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id"), index=True)
    matched_application_id: Mapped[str | None] = mapped_column(ForeignKey("applications.id"))
    proposed_status: Mapped[str | None] = mapped_column(String(30))
    proposed_fields: Mapped[dict] = mapped_column(JSON, default=dict)
    match_confidence: Mapped[str] = mapped_column(String(20), default="None")
    match_reasons: Mapped[list[str]] = mapped_column(JSON, default=list)
    candidate_job_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    review_status: Mapped[str] = mapped_column(String(20), default="needs_match", index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_actor: Mapped[str | None] = mapped_column(String(20))
    review_note: Mapped[str | None] = mapped_column(String(1000))
    automation_rule: Mapped[str | None] = mapped_column(String(100))
    automation_version: Mapped[int | None] = mapped_column()
    resulting_application_event_id: Mapped[str | None] = mapped_column(
        ForeignKey("application_events.id")
    )
    revision: Mapped[int] = mapped_column(default=1)
    application_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    draft_import_batch_id: Mapped[str | None] = mapped_column(ForeignKey("import_batches.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (
        UniqueConstraint("provider", "provider_event_id"),
        CheckConstraint(
            "review_actor IS NULL OR review_actor IN ('user', 'delegated_agent', 'system')",
            name="ck_external_review_actor",
        ),
        CheckConstraint(
            "review_actor IS NULL OR review_actor != 'system' OR "
            "(automation_rule IS NOT NULL AND automation_version IS NOT NULL AND automation_version = 1)",
            name="ck_external_system_rule",
        ),
    )
