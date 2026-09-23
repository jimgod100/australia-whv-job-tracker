from collections import Counter
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job
from app.serialization import job_record


def summary(db: Session) -> dict[str, Any]:
    jobs = list(
        db.scalars(select(Job).where(Job.archived.is_(False), Job.merged_into_id.is_(None))).all()
    )
    statuses = Counter(j.application.status for j in jobs)
    applied = [j for j in jobs if j.application.applied_at]
    responded = [j for j in applied if j.application.response_date]
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    due = [
        j
        for j in jobs
        if j.application.follow_up_date
        and j.application.status not in {"Rejected", "Withdrawn", "Accepted", "Expired"}
        and j.application.follow_up_date <= today + timedelta(days=7)
    ]
    return {
        "total": len(jobs),
        "new": statuses["Not reviewed"],
        "interested": statuses["Interested"],
        "applied": len(applied),
        "interviews": statuses["Interview"],
        "rejections": statuses["Rejected"],
        "offers": statuses["Offer"] + statuses["Accepted"],
        "statuses": statuses,
        "applications_this_week": sum(
            1
            for j in applied
            if j.application.applied_at is not None and monday <= j.application.applied_at <= today
        ),
        "response_rate": round(len(responded) / len(applied) * 100, 1) if applied else 0,
        "response_numerator": len(responded),
        "response_denominator": len(applied),
        "by_category": Counter(j.category for j in jobs),
        "by_location": Counter(j.region or j.location for j in jobs),
        "by_source": Counter(j.source for j in jobs),
        "by_specified_work": Counter(j.specified_work_status for j in jobs),
        "recent_jobs": [
            job_record(j)
            for j in sorted(jobs, key=lambda j: (j.date_discovered, j.created_at), reverse=True)[:5]
        ],
        "follow_ups": [
            job_record(j) for j in sorted(due, key=lambda j: j.application.follow_up_date or today)
        ],
    }
