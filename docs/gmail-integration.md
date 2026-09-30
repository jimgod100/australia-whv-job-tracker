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

Keep the key stable across restarts. Back up it securely if retaining refresh credentials. Do not commit credential exports, `.enc`, `.env`, client secret files or real mailbox fixtures. A lock serializes connection/sync/disconnection across workers. After an abrupt process termination, a stale `.enc.lock` can require removal **only after confirming no Gmail operation is running**; never remove the encrypted credential file to clear a lock.

## Bounded synchronization

The default first range is 30 days. Buttons provide 30/90-day ranges, or an explicit custom date in the past ten years. A bounded search combines `{in:sent in:inbox}`, an `after:` date and a configurable job-search query. Keyword matches can be unrelated; uncertain evidence requires review.

Each Sync/Continue call examines at most ten messages. When pages remain, continue the current query before changing ranges. The cursor and original start time are retained across app restarts. The last-success time advances only when all pages have been committed. Transient HTTP failures retry at most twice with short backoff; the cursor does not advance on failure. Retrying already committed messages is idempotent.

Incremental synchronization uses a two-day overlapping date query from the last successful sync, rather than Gmail History API push notifications. Explicit historical ranges can rescan older messages. This approach handles newly sent/received messages but does not monitor label changes or replay old messages newly moved into Inbox outside the overlap. It is a personal-scale manual sync design. Google date-query timezone boundaries and snippets can be incomplete; verify ambiguous evidence in Gmail.

Only metadata and a short Gmail snippet are retained: mailbox-namespaced message/thread IDs, sender/recipient addresses, subject, received/sent occurrence, capture time, attachment filenames, provider link and review/proposal data. The API field mask excludes MIME body bytes and attachment bytes, and inspects filename nesting up to four levels. No full mailbox copy, email bodies or attachment downloads are stored. Unmatched records remain proposals; no job is created automatically.

Sent messages propose Applied/Email with the sent date when application wording is present. Replies and forwards require explicit application intent in their excerpt rather than inheriting an application subject. Resume/cover metadata requires exactly one existing DocumentVersion matching the attachment filename. Incoming classifications require explicit application-related rejection/interview/offer/confirmation language. Generic negative words do not imply rejection. Only a labelled ISO interview date is parsed; incomplete snippets stay uncertain.

Gmail profile identity is retained in encrypted credential storage to construct mailbox-aware links when several Google accounts are signed into the browser. New captured links include the mailbox selector. For older evidence, the API returns a separate `resolved_source_url` only when its mailbox namespace matches the connected account; the original captured URL remains unchanged. After disconnection, older `/u/0` links can require manually switching the browser mailbox. Provider URLs contain addresses/message identifiers and are private evidence, not public documentation links.

## Disconnect and controlled verification

Disconnect attempts Google token revocation, always removes local credentials, and retains evidence/history. If revocation cannot be confirmed, remove app access in Google account settings. OAuth testing-mode refresh tokens may expire under Google policy; reconnect when required.

For real verification, use a narrow date/query range; check one relevant Sent and Inbox message, synchronize again to confirm zero duplicate creations, match and manually approve a chosen proposal, inspect its immutable event, restart the app and verify refresh/reconnect. Do not send or mutate emails. Record actual results separately from fixture CI. No real credentials or personal excerpts belong in `docs/validation.md`.
