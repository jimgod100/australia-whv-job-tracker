from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Application, Company, DocumentVersion, Duplicate, Job, JobSource
from app.repositories import list_jobs
from app.schemas import (
    ApplicationCreate,
    CompanyInput,
    DocumentInput,
    JobFilters,
    JobInput,
    MergeInput,
)
from app.serialization import application_record, job_record, record
from app.services.analytics import summary
from app.services.duplicates import detect_duplicates, job_duplicates, normalize, normalize_title
from app.services.ingestion import ManualIngestion
from app.services.jobs import add_source, company_for, create_job, merge_jobs, update_application

router = APIRouter()
DB = Annotated[Session, Depends(get_db)]


def require(db: Session, model: Any, item_id: str) -> Any:
    item = db.get(model, item_id)
    if item is None:
        raise HTTPException(404, "Record not found")
    return item


@router.get("/jobs")
def jobs(db: DB, filters: Annotated[JobFilters, Query()]) -> dict:
    items, total = list_jobs(db, filters)
    return {
        "items": [job_record(j) for j in items],
        "total": total,
        "page": filters.page,
        "page_size": filters.page_size,
    }


@router.post("/jobs", status_code=201)
def add_job(data: JobInput, db: DB) -> dict:
    return job_record(create_job(db, ManualIngestion().parse(data.model_dump())))


@router.get("/jobs/{job_id}")
def job_detail(job_id: str, db: DB) -> dict:
    job = require(db, Job, job_id)
    merged = db.scalars(select(Job).where(Job.merged_into_id == job_id)).all()
    return {
        **job_record(job),
        "duplicates": [record(d) for d in job_duplicates(db, job_id)],
        "merged_records": [job_record(j) for j in merged],
    }


@router.patch("/jobs/{job_id}")
def patch_job(job_id: str, payload: dict[str, Any], db: DB) -> dict:
    job = require(db, Job, job_id)
    if job.merged_into_id:
        raise HTTPException(409, "Edit the surviving job instead")
    current = {key: getattr(job, key) for key in JobInput.model_fields}
    data = JobInput.model_validate({**current, **payload})
    source_changed = any(
        current[k] != getattr(data, k)
        for k in ("source", "source_url", "external_job_id", "raw_advertisement", "description")
    )
    for key, value in data.model_dump().items():
        setattr(job, key, value)
    job.company_id = company_for(db, job.company).id
    job.normalized_title = normalize_title(job.title)
    if source_changed:
        add_source(db, job)
    db.flush()
    db.refresh(job)
    detect_duplicates(db, job)
    db.commit()
    db.refresh(job)
    return job_record(job)


@router.delete("/jobs/{job_id}", status_code=204)
def archive_job(job_id: str, db: DB) -> None:
    job = require(db, Job, job_id)
    job.archived = True
    db.commit()


@router.get("/applications")
def applications(db: DB, filters: Annotated[JobFilters, Query()]) -> dict:
    items, total = list_jobs(db, filters)
    return {
        "items": [
            {
                **application_record(j.application),
                "job": {"id": j.id, "title": j.title, "company": j.company},
            }
            for j in items
        ],
        "total": total,
    }


@router.post("/applications", status_code=201)
def add_application(data: ApplicationCreate, db: DB) -> dict:
    job = require(db, Job, data.job_id)
    # Job creation always creates the one application; this endpoint updates it idempotently.
    return application_record(
        update_application(
            db, job.application, data.model_dump(exclude={"job_id"}, exclude_unset=True)
        )
    )


@router.patch("/applications/{application_id}")
def patch_application(application_id: str, payload: dict[str, Any], db: DB) -> dict:
    app = require(db, Application, application_id)
    if app.job.merged_into_id:
        raise HTTPException(409, "The application belongs to a merged record")
    return application_record(update_application(db, app, payload))


@router.get("/companies")
def companies(db: DB, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=100)) -> list:
    return [
        record(c)
        for c in db.scalars(
            select(Company).order_by(Company.name).offset((page - 1) * page_size).limit(page_size)
        )
    ]


@router.post("/companies", status_code=201)
def add_company(data: CompanyInput, db: DB) -> dict:
    company = Company(**data.model_dump(), normalized_name=normalize(data.name))
    db.add(company)
    db.commit()
    return record(company)


@router.get("/sources")
def sources(db: DB) -> list:
    return [record(s) for s in db.scalars(select(JobSource).order_by(JobSource.name))]


@router.get("/documents")
def documents(db: DB) -> list:
    return [
        record(d)
        for d in db.scalars(select(DocumentVersion).order_by(DocumentVersion.created_at.desc()))
    ]


@router.post("/documents", status_code=201)
def add_document(data: DocumentInput, db: DB) -> dict:
    document = DocumentVersion(**data.model_dump())
    db.add(document)
    db.commit()
    return record(document)


@router.get("/duplicates")
def duplicates(db: DB) -> list:
    return [
        record(d) for d in db.scalars(select(Duplicate).where(Duplicate.resolution == "pending"))
    ]


@router.post("/duplicates/{duplicate_id}/dismiss")
def dismiss_duplicate(duplicate_id: str, db: DB) -> dict:
    duplicate = require(db, Duplicate, duplicate_id)
    if duplicate.resolution != "pending":
        raise HTTPException(409, "Duplicate already resolved")
    duplicate.resolution = "dismissed"
    db.commit()
    return record(duplicate)


@router.post("/duplicates/{duplicate_id}/merge")
def merge_duplicate(duplicate_id: str, data: MergeInput, db: DB) -> dict:
    return job_record(merge_jobs(db, require(db, Duplicate, duplicate_id), data.keep_job_id))


@router.get("/analytics/summary")
def analytics(db: DB) -> dict:
    return summary(db)


@router.get("/meta")
def metadata() -> dict:
    from app.domain import Eligibility, Priority, Status, Suitability

    return {
        "statuses": list(Status),
        "eligibility": list(Eligibility),
        "priorities": list(Priority),
        "suitability": list(Suitability),
    }
