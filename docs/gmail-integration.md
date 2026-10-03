# Local Gmail integration

**Real Gmail OAuth and bounded Sent/Inbox synchronization were verified locally on 30 September 2026.** Repeat sync created no duplicates and real refresh succeeded after backend restart. Seven real outgoing applications were matched and approved under explicit user delegation; canonical ApplicationEvents, timeline provenance and persistence were checked. See [the validation report](validation.md). Automated tests still use synthetic Google responses and never connect to a mailbox. Gmail is disabled by default for a fresh installation. Configure and authorize it only after reviewing this boundary.

## Permissions and Google setup

The only requested scope is `https://www.googleapis.com/auth/gmail.readonly`. It supports Inbox/Sent inspection and excerpts without permission to send, label, archive or delete messages. Google's narrower metadata scope excludes body content; this workflow needs short Gmail snippets and query filtering. Google categorizes read-only Gmail access as a restricted scope; consent/testing and any future hosted distribution must follow Google's requirements. See [Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes) and [supported OAuth web-server flow](https://developers.google.com/identity/protocols/oauth2/web-server).

1. In your Google Cloud project, enable the Gmail API and configure the OAuth consent screen. For a personal test app, add your account as a test user where required.
2. Create a **Web application** OAuth client. Register the exact redirect URI `http://localhost:3000/gmail/callback` (adjust both Google and `.env` if changing the frontend port).
3. Put the client ID and client secret in the ignored local `.env`. Never paste them into chat, a GitHub issue or a PR. Generate a Fernet encryption key locally using the command in `.env.example`, and store it as `GMAIL_TOKEN_KEY` in that same private environment file.
4. Set `GMAIL_ENABLED=true`, restart Compose, and open Activity Inbox → **Connect Gmail read-only**. Complete Google's login/consent yourself. The app never requests your password.

The callback is restricted to the local application. A random ten-minute, one-time state and PKCE verifier are encrypted on the backend; an HttpOnly SameSite browser nonce binds the callback to the browser that initiated it. The frontend removes query parameters from browser history and posts the authorization code to the backend. Cookies are forwarded only for Gmail proxy routes. Codes and tokens are not returned in API responses or added to client bundles.

## Credentials

Tokens, OAuth state and sync cursor are encrypted in `/home/tracker/.local/share/whv/gmail.enc`, in the `gmail_credentials` named volume. The key is supplied separately through backend environment variables. The backend runs as a non-root user; Linux credential files use mode 0600 and private directories. For a native Windows backend, set `GMAIL_STORAGE_PATH` to a private directory outside the repository, protected by your Windows account ACL. Encryption is not a substitute for restricting access to your `.env` and Docker host.

Keep the key stable across restarts. Back up it securely if retaining refresh credentials. Do not commit credential exports, `.enc`, `.env`, client secret files or real mailbox fixtures. A lock serializes connection/sync/disconnection across workers. The operation lock now recovers after process termination automatically; never remove the encrypted credential file or an active lock inode to clear contention.

## Bounded synchronization

Sources / Sync adds the scheduled Gmail worker and deliberate historical reconciliation. Enable the provider independently; the default interval is 20 minutes. Historical controls provide 30/90/180/365 days, custom dates and explicit full available scope up to ten years, with default 500 and maximum 2,000 distinct messages. Multiple deterministic searches combine Sent attachment/intent, confirmations, responses, existing company domains and role titles. Previously approved same-mailbox threads can add archived replies. Exact UTC boundaries, frozen run-start cutoff, 500 list pages and at most 50 known threads bound the scan. Limit flags appear in the historical report.

Collection completes before historical evidence is reconciled in occurrence order. Only unchanged connector-verified evidence can use the bounded internal system rules. Explicit intent plus complete company/title can create a job with Unknown location/WHV/March suitability and unverified specified work. Ambiguous matches, missing metadata or unsafe transitions stay in Activity Inbox. No raw MIME, message body payload or attachment bytes are requested. Encrypted credential locking is shared with manual sync. Expired authorization stops automatic retries and surfaces a reconnect requirement. See [automatic-sync.md](automatic-sync.md) and [historical-backfill.md](historical-backfill.md).

The paragraphs below describe the retained manual `/gmail/sync` route and its earlier narrow-range verification. They do not claim the wider personal 180-day backfill or scheduled real-account worker has already been verified.

The default first range is 30 days. Buttons provide 30/90-day ranges, or an explicit custom date in the past ten years. A bounded search combines `{in:sent in:inbox}`, an `after:` date and a configurable job-search query. Keyword matches can be unrelated; uncertain evidence requires review.

Each Sync/Continue call examines at most ten messages. When pages remain, continue the current query before changing ranges. The cursor and original start time are retained across app restarts. The last-success time advances only when all pages have been committed. Transient HTTP failures retry at most twice with short backoff; the cursor does not advance on failure. Retrying already committed messages is idempotent.

Incremental synchronization uses a two-day overlapping date query from the last successful sync, rather than Gmail History API push notifications. Explicit historical ranges can rescan older messages. This approach handles newly sent/received messages but does not monitor label changes or replay old messages newly moved into Inbox outside the overlap. It is a personal-scale manual sync design. Google date-query timezone boundaries and snippets can be incomplete; verify ambiguous evidence in Gmail.

Only metadata and a short Gmail snippet are retained: mailbox-namespaced message/thread IDs, sender/recipient addresses, subject, received/sent occurrence, capture time, attachment filenames, provider link and review/proposal data. The API field mask excludes MIME body bytes and attachment bytes, and inspects filename nesting up to four levels. No full mailbox copy, email bodies or attachment downloads are stored. Unmatched records remain proposals; no job is created automatically.

Sent messages propose Applied/Email with the sent date when application wording is present. Replies and forwards require explicit application intent in their excerpt rather than inheriting an application subject. Resume/cover metadata requires exactly one existing DocumentVersion matching the attachment filename. Incoming classifications require explicit application-related rejection/interview/offer/confirmation language. Generic negative words do not imply rejection. Only a labelled ISO interview date is parsed; incomplete snippets stay uncertain.

Gmail profile identity is retained in encrypted credential storage to construct mailbox-aware links when several Google accounts are signed into the browser. New captured links include the mailbox selector. For older evidence, the API returns a separate `resolved_source_url` only when its mailbox namespace matches the connected account; the original captured URL remains unchanged. After disconnection, older `/u/0` links can require manually switching the browser mailbox. Provider URLs contain addresses/message identifiers and are private evidence, not public documentation links.

## Disconnect and controlled verification

Disconnect attempts Google token revocation, always removes local credentials, and retains evidence/history. If revocation cannot be confirmed, remove app access in Google account settings. OAuth testing-mode refresh tokens may expire under Google policy; reconnect when required.

For real verification, use a narrow date/query range; check one relevant Sent and Inbox message, synchronize again to confirm zero duplicate creations, match and manually approve a chosen proposal, inspect its immutable event, restart the app and verify refresh/reconnect. Do not send or mutate emails. Record actual results separately from fixture CI. No real credentials or personal excerpts belong in `docs/validation.md`.

## Operation locks and crash recovery (2 October 2026)

The dated manual-sync verification below predates the broader worker scan. On 3 October the real worker resumed the requested 180-day historical cursor after transport failures and backend/worker recreation, including a later stopped Docker Engine. Latest GET requests have bounded transport retries; an OAuth POST transport failure is not replayed. The original frozen historical end, query strategies, record budget and staging counts survive retries. The complete historical result and subsequent scheduled-run verification remain separate gates; see [historical-backfill.md](historical-backfill.md) and [validation.md](validation.md). No Gmail message was sent or modified.

`gmail.enc.lock` is a stable, private inode, protected by a nonblocking OS-owned lock: `flock(LOCK_EX | LOCK_NB)` on Linux/Docker, or `msvcrt.locking(LK_NBLCK)` on a byte outside the diagnostic JSON on native Windows. JSON records version, PID, hostname and UTC acquisition time while an operation holds ownership. Only one process can acquire ownership; another Connect/Sync/Disconnect receives 409 without touching credentials. Unexpected lock I/O errors return a bounded 503.

The kernel, not PID guesses or timestamps, determines whether ownership remains active. Abrupt termination/container restart releases ownership automatically. The next operation safely replaces leftover or malformed metadata only after acquiring the OS lock. Even malformed metadata cannot override a still-active owner. No arbitrary timeout expires a legitimately long operation, no process is killed, and no lock file is blindly deleted.

Normal/exception cleanup truncates metadata while still owning the lock and closes the descriptor. An empty lock file deliberately remains: unlinking it can split concurrent callers across different inodes. Thus cleanup means clearing metadata and releasing ownership, not removing the pathname. Windows locks a high-offset byte so diagnostic JSON remains readable; Linux files retain 0600 inside a 0700 credential directory.

Stop every old-version worker before deploying this lock-protocol change: the earlier create-exclusive lock does not participate in the new advisory protocol. Compose recreation stops the old backend first. Supported storage is a local Windows filesystem or the local Docker named volume; distributed/network filesystems need a different coordination design and are not claimed supported.

Local Windows subprocess and actual Linux-container tests passed acquire/release, concurrent 409, malformed inactive metadata, malformed active metadata, exception cleanup, abrupt `os._exit` crash and new-storage/backend-process recovery. Real encrypted credentials survived backend recreation; an actual Google read-only profile request and expired-token refresh succeeded on 2 October. No mailbox messages or canonical application records were changed. OAuth connect/nonce/state/idempotency behavior is additionally tested with synthetic Google responses; the earlier real Sent/Inbox sync results remain dated separately in validation.md.
