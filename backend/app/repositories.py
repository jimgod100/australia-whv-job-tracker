from typing import Any

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.models import Application, Job, SourceEvidence
from app.schemas import JobFilters


def list_jobs(db: Session, filters: JobFilters) -> tuple[list[Job], int]:
    query = (
        select(Job)
        .join(Application)
        .where(Job.archived == filters.archived, Job.merged_into_id.is_(None))
    )
    if filters.q:
        term = "%" + filters.q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        query = query.where(
            or_(*(c.ilike(term, escape="\\") for c in (Job.title, Job.company, Job.location)))
        )
    for key in (
        "state",
        "region",
        "postcode",
        "category",
        "specified_work_status",
        "march_2027_suitability",
        "priority",
    ):
        if value := getattr(filters, key):
            query = query.where(getattr(Job, key) == value)
    if filters.source:
        query = query.where(
            or_(
                Job.source == filters.source,
                Job.sources.any(SourceEvidence.source == filters.source),
            )
        )
    if filters.status:
        query = query.where(Application.status == filters.status)
    if filters.submitted:
        query = query.where(Application.applied_at.is_not(None))
    if filters.offers:
        query = query.where(Application.status.in_(["Offer", "Accepted"]))
    if filters.whv_accepted:
        value = {"yes": True, "no": False, "unknown": None}[filters.whv_accepted]
        query = query.where(Job.whv_accepted.is_(value))
    for field, lower, upper in (
        (Job.date_posted, filters.posted_from, filters.posted_to),
        (Job.date_discovered, filters.discovered_from, filters.discovered_to),
    ):
        if lower:
            query = query.where(field >= lower)
        if upper:
            query = query.where(field <= upper)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    orders: dict[str, Any] = {
        "newest": Job.date_discovered.desc(),
        "oldest": Job.date_discovered.asc(),
        "priority": case((Job.priority == "High", 0), (Job.priority == "Medium", 1), else_=2),
        "suitability": case(
            *[
                (Job.march_2027_suitability == x, i)
                for i, x in enumerate(["Excellent", "Good", "Possible", "Poor", "Unknown"])
            ]
        ),
        "applied": Application.applied_at.desc().nulls_last(),
    }
    result = db.scalars(
        query.order_by(orders[filters.sort], Job.created_at.desc(), Job.id)
        .offset((filters.page - 1) * filters.page_size)
        .limit(filters.page_size)
    ).all()
    return list(result), total
