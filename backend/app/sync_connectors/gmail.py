"""Bounded historical query strategies using the supported read-only Gmail API."""

import hashlib
import re
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.evidence_schemas import EventMetadata
from app.models import Company, ExternalApplicationEvent, Job
from app.services.gmail_adapter import API_URL, access_token, google_request, message_event
from app.services.gmail_storage import GmailStorage
from app.services.sync_scheduler import SyncFailure, utc
from app.sync_connectors.base import ProviderPage
from app.sync_models import SyncRun, SyncSourceState

MESSAGE_FIELDS = "id,threadId,labelIds,internalDate,snippet,payload(headers,filename,parts(filename,parts(filename,parts(filename,parts(filename)))))"


def historical_queries(db: Session, since: date) -> list[str]:
    # Gmail after is exclusive; one-day overlap avoids losing midnight boundary messages.
    after = (since - timedelta(days=1)).strftime("%Y/%m/%d")
    base = f"after:{after}"
    queries = [
        f"in:sent {base} {{filename:resume filename:cv filename:cover_letter}}",
        f"in:sent {base} {{subject:application subject:role subject:position}}",
        f"in:inbox {base} {{subject:application subject:interview subject:offer subject:unsuccessful subject:rejected}}",
        f"in:inbox {base} {{from:seek.com.au from:indeed.com from:backpackerjobboard.com.au}}",
        f"{{in:sent in:inbox}} {base} {{resume curriculum-vitae recruitment careers}}",
    ]
    domains = sorted(
        {
            (urlsplit(company.website or "").hostname or "").removeprefix("www.").casefold()
            for company in db.scalars(select(Company))
        }
        - {"", "gmail.com", "outlook.com", "hotmail.com", "yahoo.com"}
    )
    for domain in domains[:20]:
        if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", domain):
            queries.append(f"{{in:sent in:inbox}} {base} {{from:{domain} to:{domain}}}")
    # Existing literal titles improve discovery without treating a keyword hit as an application.
    titles = sorted(
        {
            job.title
            for job in db.scalars(
                select(Job).where(Job.archived.is_(False), Job.merged_into_id.is_(None))
            )
        }
    )
    for title in titles[:20]:
        literal = " ".join(re.findall(r"[\w]+", title))[:150]
        if literal:
            queries.append(f'{{in:sent in:inbox}} {base} "{literal}"')
    return queries


def labelled_metadata(snippet: str, filenames: list[str]) -> EventMetadata:
    # Only explicit labels; do not infer employer names from mail addresses or invent roles.
    values = {}
    for field, labels in (
        ("company", r"Company|Employer"),
        ("title", r"Job title|Role title|Position title"),
    ):
        found = re.search(
            rf"\b(?:{labels})\s*:\s*(.+?)(?=\s+(?:Company|Employer|Job title|Role title|Position title|Location|Date)\s*:|$)",
            snippet,
            re.IGNORECASE,
        )
        if found:
            values[field] = found[1].strip()[: 200 if field == "company" else 250]
    return EventMetadata(**values, attachment_filenames=filenames)


def collect_page(db: Session, run: SyncRun) -> ProviderPage:
    try:
        storage = GmailStorage()
        with storage.lock():
            value = storage.load()
            if not value.get("tokens"):
                raise SyncFailure("login_required")
            token = access_token(storage, value)
            headers = {"Authorization": f"Bearer {token}"}
            if not value.get("account_email"):
                profile = google_request("GET", f"{API_URL}/profile", headers=headers)
                address = str(profile["emailAddress"]).casefold()
                if hashlib.sha256(address.encode()).hexdigest()[:20] != value["account"]:
                    raise SyncFailure("session_expired")
                value["account_email"] = address
                storage.save(value)
            cursor = dict(run.cursor)
            if "queries" not in cursor:
                source = db.get(SyncSourceState, "gmail")
                start = run.since or (
                    source.last_success_at.date() - timedelta(days=2)
                    if source and source.last_success_at
                    else date.today() - timedelta(days=30)
                )
                cursor.update(
                    {
                        "queries": historical_queries(db, start),
                        "query_index": 0,
                        "max_records": cursor.get("max_records", 500),
                        "seen_ids": [],
                        "since": start.isoformat(),
                        "until": (
                            utc(run.started_at) if run.started_at else datetime.now(UTC)
                        ).isoformat(),
                        "thread_ids": [
                            identifier.split(":", 1)[1]
                            for identifier in db.scalars(
                                select(ExternalApplicationEvent.provider_thread_id)
                                .where(
                                    ExternalApplicationEvent.provider == "gmail",
                                    ExternalApplicationEvent.review_status == "approved",
                                    ExternalApplicationEvent.provider_thread_id.like(
                                        value["account"] + ":%"
                                    ),
                                )
                                .distinct()
                                .order_by(ExternalApplicationEvent.provider_thread_id)
                                .limit(50)
                            )
                            if identifier
                            and re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", identifier.split(":", 1)[1])
                        ],
                        "thread_index": 0,
                        "pages": 0,
                    }
                )
            queries = cursor["queries"]
            index = int(cursor["query_index"])
            threads = cursor.get("thread_ids", [])
            thread_index = int(cursor.get("thread_index", 0))
            if index >= len(queries) and thread_index >= len(threads):
                return ProviderPage()
            if cursor.get("pages", 0) >= 500:
                return ProviderPage(extra_counts={"limit_reached": 1})
            if index >= len(queries):
                thread = google_request(
                    "GET",
                    f"{API_URL}/threads/{threads[thread_index]}",
                    headers=headers,
                    params={"format": "full", "fields": f"messages({MESSAGE_FIELDS})"},
                )
                messages = thread.get("messages", [])
                if not isinstance(messages, list) or len(messages) > 2000:
                    raise SyncFailure("parsing_failure")
                offset = int(cursor.get("thread_offset", 0))
                details = {str(item["id"]): item for item in messages[offset : offset + 10]}
                listing = {"messages": [{"id": identifier} for identifier in details]}
                if offset + 10 < len(messages):
                    cursor["thread_offset"] = offset + 10
                else:
                    cursor.pop("thread_offset", None)
                    cursor["thread_index"] = thread_index + 1
            else:
                details = {}
                params = {"q": queries[index], "maxResults": 10}
                if cursor.get("page_token"):
                    params["pageToken"] = cursor["page_token"]
                listing = google_request(
                    "GET", f"{API_URL}/messages", headers=headers, params=params
                )
            seen = set(cursor["seen_ids"])
            events = []
            duplicates = 0
            limited = False
            excluded = 0
            for item in listing.get("messages", []):
                identifier = str(item["id"])
                if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", identifier):
                    raise SyncFailure("parsing_failure")
                if identifier in seen:
                    duplicates += 1
                    continue
                if len(seen) >= cursor["max_records"]:
                    limited = True
                    break
                message = details.get(identifier) or google_request(
                    "GET",
                    f"{API_URL}/messages/{identifier}",
                    headers=headers,
                    params={"format": "full", "fields": MESSAGE_FIELDS},
                )
                event = message_event(message, value["account"], value["account_email"])
                seen.add(identifier)
                if event.occurred_at and (
                    event.occurred_at.date() < date.fromisoformat(cursor["since"])
                    or event.occurred_at > datetime.fromisoformat(cursor["until"])
                ):
                    excluded += 1
                    continue
                event.raw_metadata = labelled_metadata(
                    event.evidence_excerpt, event.raw_metadata.attachment_filenames
                )
                events.append(event)
            cursor["seen_ids"] = sorted(seen)
            cursor["pages"] = cursor.get("pages", 0) + 1
            next_page = listing.get("nextPageToken")
            if next_page:
                cursor["page_token"] = next_page
            elif index < len(queries):
                cursor.pop("page_token", None)
                cursor["query_index"] = index + 1
            done = limited or (
                cursor["query_index"] >= len(queries)
                and cursor.get("thread_index", 0) >= len(threads)
            )
            return ProviderPage(
                events=events,
                cursor=None if done else cursor,
                extra_counts={
                    "duplicates": duplicates,
                    "out_of_range": excluded,
                    "limit_reached": int(limited),
                },
            )
    except HTTPException as error:
        code = {
            401: "session_expired",
            409: "provider_busy",
            503: "unavailable",
            429: "rate_limited",
        }.get(error.status_code, "network_unavailable")
        raise SyncFailure(code) from None
    except (KeyError, TypeError, ValueError):
        raise SyncFailure("parsing_failure") from None
