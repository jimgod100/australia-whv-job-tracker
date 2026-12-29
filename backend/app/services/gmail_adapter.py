"""Google OAuth REST endpoints and read-only Gmail API. No mailbox writes."""

import base64
import hashlib
import re
import secrets
import time
from datetime import UTC, date, datetime, timedelta
from email.utils import getaddresses
from urllib.parse import urlencode, urlsplit

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.evidence_schemas import ExternalEventInput
from app.services.application_evidence import stage_event
from app.services.gmail_links import message_url
from app.services.gmail_storage import GmailStorage

SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API_URL = "https://gmail.googleapis.com/gmail/v1/users/me"
DEFAULT_QUERY = "{application applied interview position recruitment careers resume CV}"


def google_request(method: str, url: str, **kwargs: object) -> dict:
    # This function is never passed job/page URLs or user-provided hosts.
    try:
        for attempt in range(3):
            try:
                with httpx.Client(timeout=8, follow_redirects=False) as client:
                    response = client.request(method, url, **kwargs)  # type: ignore[arg-type]
            except httpx.HTTPError:
                # Reads are idempotent; never replay an OAuth code exchange after
                # a transport failure that may have occurred after consumption.
                if method == "GET" and attempt < 2:
                    time.sleep(attempt + 1)
                    continue
                raise
            if response.status_code in {429, 500, 502, 503, 504} and attempt < 2:
                time.sleep(attempt + 1)
                continue
            if response.status_code >= 400:
                if response.status_code == 401 or (
                    url == TOKEN_URL
                    and response.status_code == 400
                    and response.json().get("error") == "invalid_grant"
                ):
                    raise HTTPException(401, "Gmail authorization expired; reconnect interactively")
                if response.status_code == 429:
                    raise HTTPException(429, "Google rate limit reached; retry later")
                raise HTTPException(
                    502, "Google request failed; retry or reconnect Gmail if authorization expired"
                )
            return response.json() if response.content else {}
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Google is unavailable; no mailbox data was logged") from None
    raise HTTPException(502, "Google request failed")


def start_oauth(storage: GmailStorage, browser_nonce: str) -> str:
    redirect = urlsplit(settings.gmail_redirect_uri)
    if redirect.scheme not in {"http", "https"} or redirect.hostname not in {
        "localhost",
        "127.0.0.1",
    }:
        raise HTTPException(
            503, "Gmail OAuth currently supports only the private local application"
        )
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    value = storage.load()
    value["oauth"] = {
        "state": state,
        "verifier": verifier,
        "nonce": browser_nonce,
        "expires": time.time() + 600,
    }
    storage.save(value)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    )
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(
        {
            "client_id": settings.gmail_client_id,
            "redirect_uri": settings.gmail_redirect_uri,
            "response_type": "code",
            "scope": SCOPE,
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )


def finish_oauth(storage: GmailStorage, code: str, state: str, browser_nonce: str) -> None:
    value = storage.load()
    oauth = value.pop("oauth", {})
    storage.save(value)  # One-time state even when exchange fails.
    if (
        not oauth
        or oauth.get("expires", 0) < time.time()
        or not secrets.compare_digest(oauth.get("state", ""), state)
        or not browser_nonce
        or not secrets.compare_digest(oauth.get("nonce", ""), browser_nonce)
    ):
        raise HTTPException(
            400, "OAuth session expired or does not match this browser; connect again"
        )
    token = google_request(
        "POST",
        TOKEN_URL,
        data={
            "client_id": settings.gmail_client_id,
            "client_secret": settings.gmail_client_secret,
            "code": code,
            "code_verifier": oauth["verifier"],
            "redirect_uri": settings.gmail_redirect_uri,
            "grant_type": "authorization_code",
        },
    )
    if SCOPE not in token.get("scope", "").split() or not token.get("refresh_token"):
        raise HTTPException(
            400, "Read-only offline Gmail authorization was not granted; connect again"
        )
    profile = google_request(
        "GET", f"{API_URL}/profile", headers={"Authorization": f"Bearer {token['access_token']}"}
    )
    account = hashlib.sha256(profile["emailAddress"].casefold().encode()).hexdigest()[:20]
    if value.get("account") and account != value["account"]:
        raise HTTPException(409, "Disconnect before connecting another mailbox")
    value.update(
        {
            "tokens": token,
            "expires": time.time() + int(token.get("expires_in", 3600)),
            "account": account,
            "account_email": profile["emailAddress"].casefold(),
        }
    )
    storage.save(value)


def access_token(storage: GmailStorage, value: dict) -> str:
    tokens = value.get("tokens")
    if not tokens:
        raise HTTPException(409, "Connect Gmail before synchronizing")
    if value.get("expires", 0) < time.time() + 60:
        fresh = google_request(
            "POST",
            TOKEN_URL,
            data={
                "client_id": settings.gmail_client_id,
                "client_secret": settings.gmail_client_secret,
                "refresh_token": tokens["refresh_token"],
                "grant_type": "refresh_token",
            },
        )
        tokens.update(fresh)
        value["expires"] = time.time() + int(fresh.get("expires_in", 3600))
        storage.save(value)
    return str(tokens["access_token"])


def attachment_names(payload: dict) -> list[str]:
    names = [payload["filename"]] if payload.get("filename") else []
    for part in payload.get("parts", []):
        names.extend(attachment_names(part))
    return names[:20]


def message_event(message: dict, account: str, account_email: str = "") -> ExternalEventInput:
    payload = message.get("payload", {})
    headers = {header["name"].casefold(): header["value"] for header in payload.get("headers", [])}
    identifier = str(message["id"])
    # Fetch format=full with a field mask excluding MIME body data. No attachment downloads.
    return ExternalEventInput(
        provider="gmail",
        provider_event_id=f"{account}:{identifier}",
        provider_thread_id=f"{account}:{message['threadId']}",
        direction="outgoing" if "SENT" in message.get("labelIds", []) else "incoming",
        source_url=message_url(identifier, account_email),
        sender=headers.get("from", "")[:500],
        recipients=[address[:500] for _, address in getaddresses([headers.get("to", "")])][:20],
        subject=headers.get("subject", "")[:500],
        occurred_at=datetime.fromtimestamp(int(message["internalDate"]) / 1000, UTC),
        raw_metadata={"attachment_filenames": attachment_names(payload)},
        evidence_excerpt=message.get("snippet", "")[:4000],
    )


def sync_page(db: Session, storage: GmailStorage, since: date | None, query: str) -> dict:
    value = storage.load()
    token = access_token(storage, value)
    pending = value.get("pending_sync")
    if pending:
        if since is not None or query != pending["user_query"]:
            raise HTTPException(
                409, "Finish the current bounded sync before changing its date range or query"
            )
    else:
        last = value.get("last_successful_sync")
        start = since or (
            datetime.fromisoformat(last).date() - timedelta(days=2)
            if last
            else date.today() - timedelta(days=30)
        )
        if start > date.today() or start < date.today() - timedelta(days=3650):
            raise HTTPException(422, "Sync start must be within the past ten years")
        pending = {
            "query": f"{{in:sent in:inbox}} after:{start.strftime('%Y/%m/%d')} ({query})",
            "user_query": query,
            "started_at": datetime.now(UTC).isoformat(),
        }
    headers = {"Authorization": f"Bearer {token}"}
    parameters = {"q": pending["query"], "maxResults": 10}
    if pending.get("page_token"):
        parameters["pageToken"] = pending["page_token"]
    listing = google_request("GET", f"{API_URL}/messages", headers=headers, params=parameters)
    if listing.get("messages") and not value.get("account_email"):
        profile = google_request("GET", f"{API_URL}/profile", headers=headers)
        address = profile["emailAddress"].casefold()
        if hashlib.sha256(address.encode()).hexdigest()[:20] != value["account"]:
            raise HTTPException(409, "Connected mailbox does not match stored evidence identity")
        value["account_email"] = address
    created = 0
    for message in listing.get("messages", []):
        identifier = str(message["id"])
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", identifier):
            raise HTTPException(502, "Google returned an invalid message identifier")
        details = google_request(
            "GET",
            f"{API_URL}/messages/{identifier}",
            headers=headers,
            params={
                "format": "full",
                "fields": "id,threadId,labelIds,internalDate,snippet,payload(headers,filename,parts(filename,parts(filename,parts(filename,parts(filename)))))",
            },
        )
        # MIME body data and attachment bytes are excluded by the field mask.
        _, is_new = stage_event(
            db, message_event(details, value["account"], value.get("account_email", ""))
        )
        created += int(is_new)
    db.commit()  # Persist evidence before advancing the cursor; retries remain idempotent.
    next_page = listing.get("nextPageToken")
    if next_page:
        pending["page_token"] = next_page
        value["pending_sync"] = pending
    else:
        value.pop("pending_sync", None)
        value["last_successful_sync"] = pending["started_at"]
    storage.save(value)
    return {
        "created": created,
        "examined": len(listing.get("messages", [])),
        "has_more": bool(next_page),
        "last_successful_sync": value.get("last_successful_sync"),
    }


def disconnect(storage: GmailStorage) -> bool:
    value = storage.load()
    tokens = value.get("tokens", {})
    revoked = False
    if tokens:
        try:
            google_request(
                "POST",
                "https://oauth2.googleapis.com/revoke",
                data={"token": tokens.get("refresh_token") or tokens.get("access_token")},
            )
            revoked = True
        except HTTPException:
            pass
    storage.path.unlink(missing_ok=True)
    return revoked
