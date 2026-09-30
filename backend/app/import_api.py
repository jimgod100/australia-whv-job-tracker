"""Persistent review queue; approval is atomic and safe to retry."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ApplicationEvent, ImportBatch, ImportItem, Job, SourceEvidence
from app.schemas import EvidenceInput, InputModel, JobInput
from app.serialization import job_record, record
from app.services.duplicates import canonical_url
from app.services.import_history import restore_history
from app.services.import_parser import parse_input
from app.services.import_review import review_item
from app.services.jobs import create_job, source_for
from app.services.recommendations import parse_recommendations

router = APIRouter(prefix="/imports", tags=["Import review"])


class BatchInput(InputModel):
    model_config = ConfigDict(str_strip_whitespace=False)
    format: Literal["url", "text", "csv", "json", "recommendations"]
    content: str = Field(min_length=1, max_length=700000)


class ReviewInput(InputModel):
    revision: int = Field(ge=1)
    fields: dict[str, str | float | bool | None]


class Decision(InputModel):
    id: str
    revision: int = Field(ge=1)
    action: Literal["import", "attach", "skip"]
    target_job_id: str | None = None
    acknowledge_warnings: bool = False
    restore_application_history: bool = False


class ApprovalInput(InputModel):
    decisions: list[Decision] = Field(min_length=1, max_length=100)


def batch_items(db: Session, batch_id: str) -> list[ImportItem]:
    if not db.get(ImportBatch, batch_id):
        raise HTTPException(404, "Import batch not found")
    return list(
        db.scalars(
            select(ImportItem).where(ImportItem.batch_id == batch_id).order_by(ImportItem.position)
        )
    )


@router.get("")
def batches(page: int = Query(1, ge=1), db: Session = Depends(get_db)) -> list[dict]:
    return [
        record(batch) | {"original": None}
        for batch in db.scalars(
            select(ImportBatch)
            .order_by(ImportBatch.created_at.desc())
            .offset((page - 1) * 20)
            .limit(20)
        )
    ]


@router.get("/export")
def export_jobs(db: Session = Depends(get_db)) -> dict:
    return {
        "format": "whv-tracker-v1",
        "jobs": [job_record(job) for job in db.scalars(select(Job).order_by(Job.created_at))],
    }


@router.post("", status_code=201)
def stage(payload: BatchInput, db: Session = Depends(get_db)) -> dict:
    parsed = (
        parse_recommendations(payload.content)
        if payload.format == "recommendations"
        else parse_input(payload.format, payload.content)
    )
    batch = ImportBatch(format=payload.format, original=payload.content)
    db.add(batch)
    db.flush()
    for position, (original, fields, warnings) in enumerate(parsed):
        db.add(
            ImportItem(
                batch_id=batch.id,
                position=position,
                original=original,
                extracted=fields,
                warnings=warnings,
            )
        )
    db.commit()
    return get_batch(batch.id, db)


@router.get("/{batch_id}")
def get_batch(batch_id: str, db: Session = Depends(get_db)) -> dict:
    items = batch_items(db, batch_id)
    return {"id": batch_id, "items": [review_item(db, item, items) for item in items]}


@router.patch("/{batch_id}/{item_id}")
def edit_item(
    batch_id: str, item_id: str, payload: ReviewInput, db: Session = Depends(get_db)
) -> dict:
    item = db.scalar(
        select(ImportItem)
        .where(ImportItem.id == item_id, ImportItem.batch_id == batch_id)
        .with_for_update()
    )
    if not item:
        raise HTTPException(404, "Import item not found")
    if item.status != "pending" or item.revision != payload.revision:
        raise HTTPException(409, "This item changed; reload the batch before editing")
    unknown = set(payload.fields) - JobInput.model_fields.keys()
    if unknown:
        raise HTTPException(422, "Unknown job fields")
    # Partial drafts may be invalid; review reports errors and approval validates again.
    item.extracted = {**payload.fields, "raw_advertisement": item.original}
    item.revision += 1
    db.commit()
    return get_batch(batch_id, db)


@router.post("/{batch_id}/approve")
def approve(batch_id: str, payload: ApprovalInput, db: Session = Depends(get_db)) -> dict:
    if len({d.id for d in payload.decisions}) != len(payload.decisions):
        raise HTTPException(422, "An item may appear only once per request")
    items = batch_items(db, batch_id)
    by_id = {item.id: item for item in items}
    # Serialize approvals within a batch, including retries from a second browser tab.
    db.scalar(select(ImportBatch).where(ImportBatch.id == batch_id).with_for_update())
    for decision in payload.decisions:
        item = by_id.get(decision.id)
        if not item:
            raise HTTPException(404, "Import item not found in this batch")
        db.refresh(item)
        if item.status != "pending":
            continue
        if item.revision != decision.revision:
            raise HTTPException(409, "This item changed; reload before approving")
        if decision.action == "skip":
            item.status = "skipped"
        else:
            reviewed = review_item(db, item, items)
            if (
                item.warnings or reviewed["matches"] or reviewed["batch_matches"]
            ) and not decision.acknowledge_warnings:
                raise HTTPException(
                    409, "Review and acknowledge the warnings and possible duplicates"
                )
            if decision.action == "attach":
                job = db.scalar(
                    select(Job).where(Job.id == decision.target_job_id).with_for_update()
                )
                if not job or job.merged_into_id:
                    raise HTTPException(409, "Choose an existing, unmerged job")
                if job.id not in {match["id"] for match in reviewed["matches"]}:
                    raise HTTPException(422, "The selected job is not a detected match")
                # Only evidence is appended: never overwrite the existing application.
                evidence = EvidenceInput.model_validate(
                    {
                        "source": item.extracted.get("source") or "manual",
                        "url": item.extracted.get("source_url"),
                        "external_job_id": item.extracted.get("external_job_id"),
                        "raw_text": item.original,
                    }
                )
                source = source_for(db, evidence.source)
                db.add(
                    SourceEvidence(
                        job_id=job.id,
                        source_id=source.id,
                        **evidence.model_dump(),
                        canonical_url=canonical_url(evidence.url),
                    )
                )
                db.add(
                    ApplicationEvent(
                        application_id=job.application.id,
                        status=job.application.status,
                        changes={"additional_advertisement": item.id, "batch_id": batch_id},
                    )
                )
            else:
                data = JobInput.model_validate(item.extracted)
                # State is required here to avoid silently assuming every imported role is in SA.
                if not item.extracted.get("state"):
                    raise HTTPException(422, "Confirm the state before importing")
                job = create_job(db, data, commit=False)
                db.add(
                    ApplicationEvent(
                        application_id=job.application.id,
                        status=job.application.status,
                        changes={"reviewed_import": item.id, "batch_id": batch_id},
                    )
                )
                if decision.restore_application_history:
                    restore_history(db, job, item.original)
            item.job_id = job.id
            item.status = "attached" if decision.action == "attach" else "imported"
        item.revision += 1
        db.flush()
    db.commit()
    return get_batch(batch_id, db)
