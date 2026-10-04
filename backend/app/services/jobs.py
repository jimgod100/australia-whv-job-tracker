from datetime import date
from typing import Any

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (
    Application,
    ApplicationEvent,
    Company,
    Duplicate,
    ExternalApplicationEvent,
    Job,
    JobSource,
    SourceEvidence,
)
from app.schemas import ApplicationInput, JobInput
from app.serialization import record
from app.services.duplicates import canonical_url, detect_duplicates, normalize, normalize_title
from app.services.email_identity import CONFIRMATION_IDENTITY_RULE, identifying_metadata


def company_for(db: Session, name: str) -> Company:
    company = db.scalar(select(Company).where(Company.normalized_name == normalize(name)))
    if not company:
        company = Company(name=name, normalized_name=normalize(name))
        db.add(company)
        db.flush()
    return company


def source_for(db: Session, name: str) -> JobSource:
    source = db.scalar(select(JobSource).where(JobSource.name == name))
    if not source:
        source = JobSource(name=name)
        db.add(source)
        db.flush()
    return source


def add_source(db: Session, job: Job) -> None:
    source = source_for(db, job.source)
    db.add(
        SourceEvidence(
            job_id=job.id,
            source_id=source.id,
            source=job.source,
            url=job.source_url,
            canonical_url=canonical_url(job.source_url),
            external_job_id=job.external_job_id,
            raw_text=job.raw_advertisement or job.description,
        )
    )


def create_job(
    db: Session,
    data: JobInput,
    *,
    commit: bool = True,
    creation_evidence: ExternalApplicationEvent | None = None,
) -> Job:
    company = company_for(db, data.company)
    job = Job(
        **data.model_dump(), company_id=company.id, normalized_title=normalize_title(data.title)
    )
    db.add(job)
    db.flush()
    app = Application(job_id=job.id)
    db.add(app)
    db.flush()
    changes: dict[str, Any] = {"created": True}
    if creation_evidence is not None:
        # Only trusted reconciliation supplies this persisted observation. Creating a
        # draft is distinct from approving its proposed application status or dates.
        evidence = creation_evidence
        rule = f"{evidence.provider}_explicit_job_creation_v1"
        changes["external_evidence"] = {
            "id": evidence.id,
            "provider": evidence.provider,
            "provider_event_id": evidence.provider_event_id,
            "provider_thread_id": evidence.provider_thread_id,
            "occurred_at": evidence.occurred_at.isoformat() if evidence.occurred_at else None,
            "captured_at": evidence.captured_at.isoformat(),
            "source_application_date": evidence.raw_metadata.get("application_date"),
            "review_actor": "system",
            "automation_rule": rule,
            "automation_version": 1,
            "review_note": f"Job draft automatically created by rule {rule}",
            "description": "Job draft created from explicit company and title evidence; application status and dates remain unapproved.",
        }
        _, literal_confirmation, _ = identifying_metadata(evidence)
        if literal_confirmation:
            changes["external_evidence"].update(
                identity_rule=CONFIRMATION_IDENTITY_RULE,
                identified_company=data.company,
                identified_title=data.title,
            )
    db.add(ApplicationEvent(application_id=app.id, status="Not reviewed", changes=changes))
    add_source(db, job)
    db.flush()
    db.refresh(job)
    detect_duplicates(db, job)
    if commit:
        db.commit()
    db.refresh(job)
    return job


def update_application(db: Session, app: Application, payload: dict[str, Any]) -> Application:
    current = {k: getattr(app, k) for k in ApplicationInput.model_fields}
    data = ApplicationInput.model_validate({**current, **payload})
    values = data.model_dump()
    if values["status"] != app.status:
        date_field = {
            "Applied": "applied_at",
            "Interview": "interview_date",
            "Rejected": "rejection_date",
            "Offer": "offer_date",
        }.get(values["status"])
        if date_field and not values[date_field]:
            values[date_field] = date.today()
        if (
            values["status"] in {"Interview", "Rejected", "Offer", "Accepted"}
            and not values["response_date"]
        ):
            values["response_date"] = date.today()
    changes = {
        k: {"from": getattr(app, k), "to": v} for k, v in values.items() if getattr(app, k) != v
    }
    for key, value in values.items():
        setattr(app, key, value)
    if changes:
        db.add(
            ApplicationEvent(
                application_id=app.id, status=app.status, changes=jsonable_encoder(changes)
            )
        )
    db.commit()
    db.refresh(app)
    return app


def merge_jobs(db: Session, duplicate: Duplicate, keep_id: str) -> Job:
    if duplicate.resolution != "pending" or keep_id not in {
        duplicate.job_id,
        duplicate.candidate_id,
    }:
        raise HTTPException(409, "This duplicate is no longer pending or the survivor is invalid")
    other_id = duplicate.candidate_id if keep_id == duplicate.job_id else duplicate.job_id
    jobs = list(
        db.scalars(
            select(Job).where(Job.id.in_([keep_id, other_id])).order_by(Job.id).with_for_update()
        ).all()
    )
    by_id = {j.id: j for j in jobs}
    keep, other = by_id[keep_id], by_id[other_id]
    if keep.merged_into_id or other.merged_into_id:
        raise HTTPException(409, "A job was already merged; refresh before continuing")
    # Preserve both applications and their entire audit trails. The losing job is retained.
    for evidence in other.sources:
        db.add(
            SourceEvidence(
                **{k: v for k, v in record(evidence).items() if k not in {"id", "job_id"}},
                job_id=keep.id,
            )
        )
    keep.notes += f"\nMerged record {other.id}: {other.title}. Original application and evidence retained.\n{other.notes}"
    other.archived = True
    other.merged_into_id = keep.id
    for item in db.scalars(
        select(Duplicate).where(
            or_(Duplicate.job_id == other.id, Duplicate.candidate_id == other.id),
            Duplicate.resolution == "pending",
        )
    ):
        item.resolution = "merged" if item.id == duplicate.id else "superseded"
    db.flush()
    db.refresh(keep)
    detect_duplicates(db, keep)
    db.commit()
    db.refresh(keep)
    return keep
