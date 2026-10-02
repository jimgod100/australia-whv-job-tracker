import re
import unicodedata
from difflib import SequenceMatcher
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Duplicate, Job


def normalize(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def normalize_title(value: str) -> str:
    return " ".join(
        word
        for word in normalize(value).split()
        if word not in {"casual", "temporary", "full", "time", "part", "the", "a"}
    )


def canonical_url(url: str | None) -> str | None:
    if not url:
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    # Gmail identifies a message in the fragment. Removing it makes every
    # message in one mailbox look like the same source advertisement.
    fragment = parts.fragment if parts.hostname == "mail.google.com" else ""
    if parts.hostname == "mail.google.com" and not fragment:
        return None
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid", "ref"}
    ]
    return urlunsplit(
        (
            parts.scheme.lower(),
            parts.netloc.lower(),
            parts.path.rstrip("/"),
            urlencode(sorted(query)),
            fragment,
        )
    )


def matching_reasons(job: Job, candidate: Job) -> list[str]:
    reasons: list[str] = []
    job_urls = {canonical_url(job.source_url)} | {canonical_url(s.url) for s in job.sources}
    other_urls = {canonical_url(candidate.source_url)} | {
        canonical_url(s.url) for s in candidate.sources
    }
    if (job_urls & other_urls) - {None}:
        reasons.append("Same canonical source URL (tracking parameters ignored)")
    identities = {
        (s.source.casefold(), s.external_job_id) for s in job.sources if s.external_job_id
    }
    other_ids = {
        (s.source.casefold(), s.external_job_id) for s in candidate.sources if s.external_job_id
    }
    if identities & other_ids:
        reasons.append("Same external job ID within the same source")
    company_similarity = SequenceMatcher(
        None, normalize(job.company), normalize(candidate.company)
    ).ratio()
    title_similarity = SequenceMatcher(
        None, normalize_title(job.title), normalize_title(candidate.title)
    ).ratio()
    same_location = bool(
        job.location
        and candidate.location
        and normalize(job.location) == normalize(candidate.location)
    ) or bool(job.postcode and job.postcode == candidate.postcode)
    known_names = bool(
        normalize(job.company)
        and normalize(candidate.company)
        and normalize_title(job.title)
        and normalize_title(candidate.title)
    )
    if (
        known_names
        and company_similarity == 1
        and normalize_title(job.title) == normalize_title(candidate.title)
    ):
        reasons.append("Same company and normalized title")
    elif known_names and company_similarity >= 0.80 and title_similarity >= 0.78 and same_location:
        reasons.append(
            f"Similar company and title ({round(title_similarity * 100)}% title similarity), same location/postcode"
        )
    if reasons and job.date_posted and candidate.date_posted:
        gap = abs((job.date_posted - candidate.date_posted).days)
        reasons.append(
            f"Posting dates are {gap} days apart"
            + ("; may be a separate recruitment round" if gap > 60 else "")
        )
    return reasons


def detect_duplicates(db: Session, job: Job) -> None:
    # Personal-scale full candidate scan also catches misspelled company names.
    candidates = db.scalars(select(Job).where(Job.id != job.id, Job.merged_into_id.is_(None))).all()
    for candidate in candidates:
        reasons = matching_reasons(job, candidate)
        first, second = sorted((job.id, candidate.id))
        existing = db.scalar(
            select(Duplicate).where(Duplicate.job_id == first, Duplicate.candidate_id == second)
        )
        if reasons and not existing:
            db.add(Duplicate(job_id=first, candidate_id=second, reasons=reasons))
        elif existing and existing.resolution == "pending":
            if reasons:
                existing.reasons = reasons
            else:
                db.delete(existing)


def job_duplicates(db: Session, job_id: str) -> list[Duplicate]:
    return list(
        db.scalars(
            select(Duplicate).where(
                or_(Duplicate.job_id == job_id, Duplicate.candidate_id == job_id),
                Duplicate.resolution == "pending",
            )
        ).all()
    )
