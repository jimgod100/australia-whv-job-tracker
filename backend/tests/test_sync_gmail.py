import time
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Company
from app.services.gmail_storage import GmailStorage
from app.services.sync_scheduler import SyncFailure
from app.sync_connectors import gmail
from app.sync_models import SyncRun
from tests.test_gmail import message
from tests.test_sync_reconciliation import observation, reconcile


def credentials(storage: GmailStorage) -> None:
    storage.save(
        {
            "tokens": {"access_token": "fixture-access"},
            "expires": time.time() + 3600,
            "account": "a" * 20,
            "account_email": "fixture@example.test",
        }
    )


def test_historical_queries_include_explicit_scope_and_known_domains(session: Session) -> None:
    session.add(
        Company(
            name="Fictional Employer",
            normalized_name="fictional employer",
            website="https://jobs.example.test",
        )
    )
    session.commit()
    since = date.today() - timedelta(days=180)
    queries = gmail.historical_queries(session, since)
    assert len(queries) >= 6
    assert all(f"after:{(since - timedelta(days=1)):%Y/%m/%d}" in item for item in queries)
    assert any("in:sent" in item and "filename:resume" in item for item in queries)
    assert any("from:jobs.example.test" in item for item in queries)
    assert any("from:seek.com.au" in item for item in queries)


def test_readonly_pagination_resume_and_overlapping_query_deduplication(
    session: Session, configured: GmailStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    credentials(configured)
    requests: list[tuple[str, str, dict]] = []

    def request(method: str, url: str, **kwargs: object) -> dict:
        requests.append((method, url, kwargs))
        if url.endswith("/messages"):
            return {
                "messages": [{"id": "fixture-old"}],
                **(
                    {"nextPageToken": "fixture-page"}
                    if not kwargs["params"].get("pageToken")
                    else {}
                ),
            }
        result = message("fixture-old", True, "Application for Vintage Cellar Hand")
        result["snippet"] = "Company: Demo Winery Job title: Vintage Cellar Hand"
        return result

    monkeypatch.setattr(gmail, "google_request", request)
    run = SyncRun(
        provider="gmail",
        since=date(2026, 9, 1),
        started_at=datetime(2026, 10, 2, tzinfo=UTC),
        cursor={"max_records": 500},
    )
    first = gmail.collect_page(session, run)
    assert len(first.events) == 1 and first.cursor["page_token"] == "fixture-page"
    assert first.events[0].raw_metadata.company == "Demo Winery"
    assert first.events[0].occurred_at.year == 2026
    run.cursor = first.cursor
    second = gmail.collect_page(session, run)
    assert second.events == [] and second.extra_counts["duplicates"] == 1
    assert second.cursor["query_index"] == 1 and "page_token" not in second.cursor
    run.cursor = second.cursor
    assert gmail.collect_page(session, run).extra_counts["duplicates"] == 1
    assert all(method == "GET" for method, _, _ in requests)
    gets = [kwargs["params"] for _, url, kwargs in requests if not url.endswith("/messages")]
    assert (
        len(gets) == 1
        and "body" not in gets[0]["fields"]
        and "attachmentId" not in gets[0]["fields"]
    )
    assert gets[0]["format"] == "full"


def test_record_budget_and_missing_metadata_are_explicit(
    session: Session, configured: GmailStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    credentials(configured)

    def request(_method: str, url: str, **_kwargs: object) -> dict:
        return (
            {"messages": [{"id": "one"}, {"id": "two"}]}
            if url.endswith("/messages")
            else message("one", True, "Application")
        )

    monkeypatch.setattr(gmail, "google_request", request)
    page = gmail.collect_page(
        session,
        SyncRun(
            provider="gmail",
            since=date(2026, 9, 1),
            started_at=datetime(2026, 10, 2, tzinfo=UTC),
            cursor={"max_records": 1},
        ),
    )
    assert len(page.events) == 1 and page.cursor is None and page.extra_counts["limit_reached"] == 1
    assert page.events[0].raw_metadata.company is None and page.events[0].raw_metadata.title is None


@pytest.mark.parametrize(
    ("status", "code"), [(401, "session_expired"), (429, "rate_limited"), (409, "provider_busy")]
)
def test_gmail_connector_errors_are_bounded_and_sanitized(
    session: Session,
    configured: GmailStorage,
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    code: str,
) -> None:
    credentials(configured)

    def forbidden(*_args: object, **_kwargs: object) -> dict:
        raise HTTPException(status, "fixture-private-address@example.test")

    monkeypatch.setattr(gmail, "google_request", forbidden)
    with pytest.raises(SyncFailure) as raised:
        gmail.collect_page(session, SyncRun(provider="gmail", cursor={}))
    assert raised.value.code == code and "fixture-private" not in str(raised.value)


def test_known_approved_threads_find_archived_replies_without_raw_bodies(
    session: Session, configured: GmailStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    credentials(configured)
    reconcile(session, observation())
    calls = []

    def request(method: str, url: str, **kwargs: object) -> dict:
        calls.append((method, url, kwargs))
        if "/threads/" in url:
            reply = message("archived-reply", False, "Your application was unsuccessful")
            reply["labelIds"] = []
            return {"messages": [reply]}
        return {}

    monkeypatch.setattr(gmail, "google_request", request)
    run = SyncRun(
        provider="gmail",
        since=date(2026, 9, 1),
        started_at=datetime(2026, 10, 2, tzinfo=UTC),
        cursor={},
    )
    for _ in range(50):
        page = gmail.collect_page(session, run)
        if page.events:
            assert page.events[0].provider_event_id.endswith(":archived-reply")
            assert page.events[0].direction == "incoming"
        if page.cursor is None:
            break
        run.cursor = page.cursor
    else:
        pytest.fail("Bounded known-thread phase did not finish")
    assert len(page.events) == 1
    thread_calls = [item for item in calls if "/threads/" in item[1]]
    assert len(thread_calls) == 1 and all(item[0] == "GET" for item in calls)
    assert "body" not in thread_calls[0][2]["params"]["fields"]


def test_overlap_boundary_is_filtered_and_invalid_metadata_is_not_invented(
    session: Session, configured: GmailStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    credentials(configured)

    def request(_method: str, url: str, **_kwargs: object) -> dict:
        if url.endswith("/messages"):
            return {"messages": [{"id": "out-of-scope"}]}
        return message("out-of-scope", True, "Application")

    monkeypatch.setattr(gmail, "google_request", request)
    page = gmail.collect_page(
        session, SyncRun(provider="gmail", since=date(2026, 9, 20), cursor={})
    )
    assert page.events == [] and page.extra_counts["out_of_range"] == 1

    def malformed(_method: str, _url: str, **_kwargs: object) -> dict:
        return {"messages": [{"wrong": "shape"}]}

    monkeypatch.setattr(gmail, "google_request", malformed)
    with pytest.raises(SyncFailure) as raised:
        gmail.collect_page(session, SyncRun(provider="gmail", cursor={}))
    assert raised.value.code == "parsing_failure"
