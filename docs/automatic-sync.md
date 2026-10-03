# Automatic application synchronization

Implementation continues on `feature/automatic-application-sync`, based on merged main `b9045b8`. A fourth Compose service runs the durable scheduler, Gmail API connector and dedicated persistent-browser history connectors. Sources / Sync exposes provider controls, historical reports and interactive reauthentication. Synthetic tests and isolated production Docker verification are recorded separately from personal-account verification in [validation.md](validation.md).

## Implemented reconciliation boundary

Connector-verified inputs use the existing ExternalApplicationEvent staging, deterministic matching and append-only ApplicationEvent path. Public imports remain proposals. Public approval endpoints accept user/delegated-agent actors; they cannot claim `system`. The internal system decision records a rule identifier/version on external evidence and immutable canonical history, with database constraints requiring rule provenance.

Safe transitions are Not reviewed/Interested/Preparing → Applied; Applied/Follow-up → Interview; Applied/Follow-up/Interview → Rejected or Offer. Terminal states cannot regress automatically. Exact provider identity, explicit intent, one deterministic job match, consistent metadata, exact occurrence date and nonconflicting fields are required. Replies without new application intent, missing dates, approximate/ambiguous matches and stale/conflicting states remain in Activity Inbox. An earlier response date is preserved when a later response advances the lifecycle.

Complete explicit application metadata may create a job through the existing job service. Missing company/title stays unmatched. Unknown location/state/country stay Unknown, and WHV acceptance stays unknown; specified work stays Unclear / requires verification and March suitability stays Unknown. Automation never establishes visa eligibility.

The existing `resulting_application_event_id` foreign key already supports multiple external records pointing to one canonical milestone. Same-status evidence links only to a verified same-date event; no prior ApplicationEvent is rewritten and no additional logical transition is emitted. PostgreSQL advisory transaction locking serializes worker reconciliation across providers.

## Scheduling foundation

SyncSourceState and SyncRun persist health, attempts, successes, sanitized failures, counters, requested historical scope and page cursor. Atomic ten-minute provider leases prevent concurrent ownership; an expired lease resumes the same run/cursor after a worker failure. Provider failures back off with a 24-hour ceiling and do not block other providers. Login-required, expired-session and CAPTCHA failures require interactive recovery instead of endless retry.

Default intervals: Gmail 20 minutes, SEEK/Indeed 180 minutes, Backpacker 360 minutes. Environment flags initialize each provider independently; new sources start disabled by default. The local `/sync/sources` and `/sync/runs` APIs expose operational information without credentials or lease ownership. Explicit historical requests enforce a ten-year date maximum and a 2,000-record request ceiling; connector processing must enforce that budget.

Migration `c94e18b276a0` follows `a812c4e7b901`; `e32849a5d671` adds run-evidence associations and short-lived authentication-session state. Legacy review fields remain unchanged. Downgrade checks refuse existing system-approved evidence before dropping report tables because the earlier schema cannot represent that provenance truthfully. Use a verified pre-upgrade backup rather than relabeling system approvals.

## Provider collection and local authentication

Sync now resumes an existing queued/running/failed run with its original scope, message budget and committed cursor. It does not replace an interrupted historical backfill with a new manual run. An explicit different historical range is rejected while that run remains unfinished. A manual retry can request an immediate attempt; ordinary scheduled failures retain provider backoff, and reauthentication-required sources cannot be retried until reconnected.

Gmail uses the existing encrypted credential store and OS operation lock. Historical runs collect bounded pages before dated evidence is reconciled chronologically. Platform runs navigate only fixed account-history URLs, reuse repository DOM adapters, and stop on login redirects, active challenges or unfamiliar markup. Pagination, scrolling and record budgets are bounded; ceilings appear as partial coverage rather than a completeness claim. Generic semantic history remains an explicit manual import because no generic account URL is configured.

Each job board has its own persistent Chromium profile in the private `browser_sessions` volume outside source directories. Sessions are never copied from another browser. On native Windows, authentication opens a visible Chromium window. Docker uses an isolated Xvfb desktop, password-protected x11vnc and a noVNC viewer bound to host loopback port 6080. The random viewer password is short-lived, stored only in private control files and passed in a URL fragment rather than an HTTP query. Clipboard integration and browser password saving are disabled. Changing the viewer port requires setting `SYNC_BROWSER_PORT` consistently.

Click Re-authenticate, open the local browser, authenticate yourself, then click Verify history access. The helper validates account-history records or an explicit empty-history message, closes Chromium and the viewer, removes temporary controls, and only then unblocks the scheduled worker. Cancellation, expiry and interrupted helpers remain visible; the user handles credentials, MFA and CAPTCHA. Authentication helpers run separately so an open login window does not stop Gmail or another provider.

The isolated four-service Docker stack passed real health checks, fresh migrations, restart/recreation/down-up persistence and Chromium E2E checks. The backed-up personal stack was also migrated to `e32849a5d671` and rebuilt with four healthy services. Its real 180-day Gmail backfill completed after worker recreation and Docker Engine restart, preserving original canonical history. An overdue real scheduled Gmail run then started automatically after another Engine restart, resumed the same run after a deliberate worker-only stop/start, and completed successfully with the next check persisted twenty minutes later. These results do not establish authenticated scheduled job-board sessions or make incomplete email metadata sufficient for automatic approval; see the dated [validation report](validation.md).

Gmail GET transport failures use at most two retries with short delays. OAuth POST transport failures are not replayed because a one-time authorization code may already have been consumed. Exhausted attempts remain provider-local failures with durable cursors and scheduler backoff; private URL/exception metadata is not logged. A resumed failed run clears its completion timestamp while preserving its original start, historical range, record budget and progress.

The user selected **180 days** for the first Gmail historical reconciliation. Authenticated Backpacker account history was observed on 2 October 2026: 11 visible application rows with Sent, Viewed and Deleted statuses, application/job IDs and full local date strings. Company was absent and timezone unspecified. Deleted is not an employer rejection; no company or timezone will be inferred. The current visible Codex browser session is not assumed transferable to a persistent Playwright profile; no cookies or hidden session data were copied.

“Automatic” does not mean arbitrary. Only deterministic high-confidence evidence may change canonical state without manual review.
