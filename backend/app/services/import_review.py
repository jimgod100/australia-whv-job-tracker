from datetime import date
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ImportItem, Job, SourceEvidence
from app.schemas import JobInput, safe_url
from app.serialization import record
from app.services.duplicates import canonical_url, matching_reasons, normalize, normalize_title
from app.services.import_history import exported_application
from app.services.intelligence import intelligence


def candidate_for(fields: dict[str, Any]) -> Job:
    # A partial model enables duplicate review before required fields are completed.
    try:
        url = (
            safe_url(fields.get("source_url"))
            if isinstance(fields.get("source_url"), str)
            else None
        )
    except ValueError:
        url = None
    candidate = Job(
        title=str(fields.get("title") or ""),
        company=str(fields.get("company") or ""),
        location=str(fields.get("location") or ""),
        postcode=fields.get("postcode"),
        source=str(fields.get("source") or "manual"),
        source_url=url,
        external_job_id=fields.get("external_job_id"),
        sources=[
            SourceEvidence(
                source=str(fields.get("source") or "manual"),
                external_job_id=str(fields["external_job_id"])
                if fields.get("external_job_id")
                else None,
                canonical_url=canonical_url(url),
            )
        ],
    )
    try:
        candidate.date_posted = (
            date.fromisoformat(str(fields["date_posted"])) if fields.get("date_posted") else None
        )
    except ValueError:
        candidate.date_posted = None
    return candidate


def review_item(db: Session, item: ImportItem, peers: list[ImportItem]) -> dict[str, Any]:
    fields = item.extracted
    errors = []
    try:
        JobInput.model_validate(fields)
    except ValidationError as exc:
        errors = [
            {"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()
        ]
    if not fields.get("state"):
        errors.append({"field": "state", "message": "Confirm the state before importing"})
    missing = [
        key
        for key in (
            "title",
            "company",
            "location",
            "state",
            "postcode",
            "date_posted",
            "start_date",
            "whv_evidence",
            "specified_work_source",
        )
        if not fields.get(key)
    ]
    matches = []
    candidate = candidate_for(fields)
    for existing in db.scalars(select(Job).where(Job.merged_into_id.is_(None))):
        reasons = matching_reasons(candidate, existing)
        if reasons:
            flags = intelligence(existing)
            if (
                "Previously rejected" in flags
                and candidate.date_posted
                and existing.date_posted
                and candidate.date_posted > existing.date_posted
            ):
                flags.append("Possible new advertisement for a previously rejected position")
            matches.append(
                {
                    "id": existing.id,
                    "title": existing.title,
                    "company": existing.company,
                    "status": existing.application.status,
                    "reasons": reasons,
                    "flags": flags,
                }
            )
    peer_matches = []
    peer_reasons = {}
    for peer in peers:
        if peer.id == item.id or peer.status != "pending":
            continue
        reasons = matching_reasons(candidate, candidate_for(peer.extracted))
        if reasons:
            peer_matches.append(peer.position + 1)
            peer_reasons[str(peer.position + 1)] = reasons
    exported = exported_application(item.original)
    return {
        "exported_application": {"status": str(exported.get("status", "Not reviewed"))}
        if exported is not None
        else None,
        **record(item),
        "errors": errors,
        "missing": missing,
        "matches": matches,
        "batch_matches": peer_matches,
        "batch_matching_reasons": peer_reasons,
        "normalized_title": normalize_title(str(fields.get("title", ""))),
        "normalized_company": normalize(str(fields.get("company", ""))),
    }
