import json
from typing import Any

from sqlalchemy.orm import Session

from app.models import ApplicationEvent, Job, SourceEvidence
from app.schemas import ApplicationInput, EvidenceInput
from app.services.duplicates import canonical_url
from app.services.jobs import source_for


def exported_application(original: str) -> dict[str, Any] | None:
    try:
        payload = json.loads(original)
    except ValueError:
        return None
    if isinstance(payload, dict) and isinstance(payload.get("application"), dict):
        return payload["application"]
    return None


def restore_history(db: Session, job: Job, original: str) -> None:
    exported = exported_application(original)
    if exported is None:
        return
    validated = ApplicationInput.model_validate(
        {k: v for k, v in exported.items() if k in ApplicationInput.model_fields}
    )
    for key, value in validated.model_dump().items():
        setattr(job.application, key, value)
    # Preserve original event IDs/timestamps verbatim in an explicit import audit event.
    # Do not fabricate dates or rewrite earlier events as if recorded by this database.
    db.add(
        ApplicationEvent(
            application_id=job.application.id,
            status=job.application.status,
            changes={"imported_application_snapshot": exported},
        )
    )
    payload = json.loads(original)
    sources = payload.get("sources", [])
    if isinstance(sources, list):
        for source in sources:
            if not isinstance(source, dict):
                continue
            evidence = EvidenceInput.model_validate(
                {
                    "source": source.get("source") or "manual",
                    "url": source.get("url"),
                    "external_job_id": source.get("external_job_id"),
                    "raw_text": json.dumps(source, ensure_ascii=False),
                }
            )
            source_record = source_for(db, evidence.source)
            db.add(
                SourceEvidence(
                    job_id=job.id,
                    source_id=source_record.id,
                    **evidence.model_dump(),
                    canonical_url=canonical_url(evidence.url),
                )
            )
