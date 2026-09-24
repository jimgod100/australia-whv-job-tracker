from typing import Any

from sqlalchemy.inspection import inspect

from app.models import Application, Job
from app.services.intelligence import intelligence


def record(obj: Any) -> dict[str, Any]:
    return {column.key: getattr(obj, column.key) for column in inspect(obj).mapper.column_attrs}


def application_record(app: Application) -> dict[str, Any]:
    return {**record(app), "history": [record(item) for item in app.history]}


def job_record(job: Job) -> dict[str, Any]:
    return {
        **record(job),
        "attention": intelligence(job),
        "application": application_record(job.application),
        "sources": [record(item) for item in job.sources],
    }
