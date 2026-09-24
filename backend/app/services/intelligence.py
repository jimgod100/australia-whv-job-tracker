from datetime import date, timedelta

from app.models import Job


def intelligence(job: Job) -> list[str]:
    flags = []
    app = job.application
    if app.status != "Not reviewed" or len(app.history) > 1:
        flags.append("Previously reviewed")
    if app.applied_at or any(e.status == "Applied" for e in app.history):
        flags.append("Previously applied")
    if app.rejection_date or any(e.status == "Rejected" for e in app.history):
        flags.append("Previously rejected")
    if (
        app.follow_up_date
        and app.follow_up_date <= date.today() + timedelta(days=7)
        and app.status not in {"Rejected", "Withdrawn", "Accepted", "Expired"}
    ):
        flags.append(
            "Follow-up due" if app.follow_up_date <= date.today() else "Follow-up this week"
        )
    if job.closing_date and job.closing_date < date.today():
        flags.append("Possibly expired: closing date passed")
    elif job.date_posted and job.date_posted < date.today() - timedelta(days=90):
        flags.append("Possibly expired: advertised over 90 days ago")
    return flags
