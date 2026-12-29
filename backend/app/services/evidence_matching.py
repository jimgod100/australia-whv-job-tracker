from email.utils import parseaddr
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, ExternalApplicationEvent, Job
from app.services.duplicates import canonical_url, normalize, normalize_title
from app.services.email_identity import BOARD_CONFIRMATION_RULE, identifying_metadata


def match_event(db: Session, event: ExternalApplicationEvent) -> None:
    candidates: list[tuple[Job, list[str], bool]] = []
    metadata, literal_confirmation, identity_conflict = identifying_metadata(event)
    company = normalize(metadata.get("company") or "")
    title = normalize_title(metadata.get("title") or "")
    subject = normalize(event.subject)
    addresses = event.recipients if event.direction == "outgoing" else [event.sender or ""]
    domains = {parseaddr(value)[1].split("@")[-1].casefold() for value in addresses if "@" in value}
    companies = {item.id: item for item in db.scalars(select(Company)).all()}
    thread_jobs = set()
    if event.provider_thread_id:
        thread_jobs = set(
            db.scalars(
                select(ExternalApplicationEvent.matched_job_id).where(
                    ExternalApplicationEvent.provider == event.provider,
                    ExternalApplicationEvent.provider_thread_id == event.provider_thread_id,
                    ExternalApplicationEvent.review_status == "approved",
                )
            ).all()
        )
    for job in db.scalars(
        select(Job).where(Job.archived.is_(False), Job.merged_into_id.is_(None))
    ).all():
        reasons: list[str] = []
        strong = False
        urls = {canonical_url(job.source_url)} | {
            canonical_url(source.url) for source in job.sources
        }
        source_url = canonical_url(event.source_url)
        if source_url and source_url in urls:
            reasons.append("Exact canonical source URL")
            strong = True
        external_id = metadata.get("external_job_id")
        job_provider = metadata.get("external_job_provider", event.provider)
        if external_id and any(
            source.external_job_id == external_id
            and source.source.casefold().replace(" ", "_") == job_provider
            for source in job.sources
        ):
            if job_provider == event.provider:
                reasons.append("External job ID within the same provider")
                strong = True
            elif (
                metadata.get("identity_rule") == BOARD_CONFIRMATION_RULE
                and title
                and title == job.normalized_title
            ):
                reasons.append("Exact advertised job ID and title in a board confirmation")
                strong = True
        if job.id in thread_jobs:
            reasons.append("Same thread as previously approved evidence")
            strong = True
        company_match = bool(company and company == normalize(job.company))
        title_match = bool(title and title == job.normalized_title)
        if company_match:
            reasons.append("Company exact normalized match")
        if title_match:
            reasons.append("Title exact normalized match")
        if job.normalized_title and f" {job.normalized_title} " in f" {normalize_title(subject)} ":
            reasons.append("Job title appears in subject")
            title_match = True
        if f" {normalize(job.company)} " in f" {subject} ":
            reasons.append("Company appears in subject")
            company_match = True
        website = companies[job.company_id].website
        if (
            website
            and (urlsplit(website).hostname or "").removeprefix("www.").casefold() in domains
        ):
            reasons.append("Employer email domain matches company website")
            company_match = True
        strong = strong or (company_match and title_match)
        if literal_confirmation and company_match and title_match:
            reasons.append("Literal application confirmation identifies company and title")
        if identity_conflict:
            strong = False
        if reasons:
            if (
                event.occurred_at
                and abs((event.occurred_at.date() - job.date_discovered).days) <= 7
            ):
                reasons.append("Evidence date within seven days of discovery")
            candidates.append((job, reasons, strong))
    strong_candidates = [candidate for candidate in candidates if candidate[2]]
    # More than one strong match is always ambiguous, even if one has more signals.
    shortlist = strong_candidates or candidates
    event.candidate_job_ids = [job.id for job, _, _ in shortlist]
    if len(strong_candidates) == 1:
        job, reasons, _ = strong_candidates[0]
        event.matched_job_id = job.id
        event.matched_application_id = job.application.id
        event.match_confidence = "High"
        event.match_reasons = reasons
        event.review_status = "pending" if event.source_type != "uncertain" else "needs_review"
    else:
        event.matched_job_id = None
        event.matched_application_id = None
        event.match_confidence = "Low" if shortlist else "None"
        event.match_reasons = [
            "Multiple plausible jobs; choose a job"
            if len(shortlist) > 1
            else "Insufficient identifying evidence"
        ]
        event.review_status = "needs_match"
    if identity_conflict:
        event.review_status = "needs_review"
        event.match_reasons.append("Conflicting or multiple literal application identities")
