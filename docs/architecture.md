# Architecture

```mermaid
flowchart LR
  Browser[Browser / Next.js React] --> Proxy[Next.js same-origin API proxy]
  Proxy --> API[FastAPI routes + validation]
  API --> Services[Job / application / duplicate services]
  Services --> ORM[SQLAlchemy repositories]
  ORM --> DB[(PostgreSQL)]
  Manual[URL / text / CSV / JSON] --> Review[Persistent import review queue]
  Review --> API
  Gmail[Gmail readonly Sent / Inbox] --> Evidence[Persistent external proposals]
  Platforms[Visible platform adapters] --> Evidence
  GPT[ChatGPT recommendation JSON] --> Review
  Evidence --> Matching[Deterministic matching + candidate reasons]
  Matching --> Decision{Verified deterministic evidence?}
  Decision -->|Safe exact transition| System[System rule and version]
  System --> Services
  Decision -->|Uncertain or conflicting| Human[Review in Activity Inbox]
  Human --> Services
  Services --> History[Immutable application events]
```

The Next.js frontend uses reusable feature components. FastAPI owns validation and all business rules. SQLAlchemy issues parameterized queries. Alembic owns the schema; application startup never calls create_all. SQLite is an optional development/test fallback, not the production target.

Each job has exactly one application; every application edit appends an immutable event. Each imported advertisement has independent source evidence. Potential duplicates are review records, not deletion instructions. A merge copies evidence to the survivor and archives the other job while retaining its application and history. Survivor fields and application remain authoritative; the detail view exposes retained records so conflicts can be reviewed.

No automated legal determination is made. Regional location alone has no effect on eligibility. Confirmed assessments require a visa subclass, postcode, reason, source and assessment date. User-entered confirmation does not independently verify authenticity. The app does not calculate qualifying visa days.

March suitability is a transparent user classification with a mandatory explanation. No opaque priority scoring. Unknown and false remain distinct for visa acceptance, transport and accommodation.

Initial duplicate detection combines canonical URLs, source-scoped external IDs, normalized titles, company/location similarity and posting date context. A personal-scale candidate scan favors recall over indexing complexity. At larger scale, use PostgreSQL pg_trgm candidate retrieval and a background review queue. Source URLs and IDs are intentionally not globally unique: preserving duplicate submissions is a requirement; evidence indexes support later retrieval. Company normalized names, source names and application job IDs are unique.

Raw copied advertisements are stored as text and never interpreted as HTML or executable instructions. Job ingestion does no network fetching. Gmail alone calls fixed Google OAuth/API endpoints with read-only permissions. External evidence is keyed by provider identity, sanitized and matched before canonical changes. Verified internal connectors can apply exact, safe transitions with system rule/version provenance; public imports and uncertain evidence use explicit review. Original evidence and prior history remain immutable; concurrency revisions and application snapshots prevent approving stale proposals. See [application evidence](application-evidence.md), [Gmail integration](gmail-integration.md) and [platform capture](platform-import.md).

Local deployment is single-user and loopback-only. Hosted mode requires a server-side API token and a separate user-access gate on the frontend (Azure Container Apps built-in authentication); never expose the local frontend as a public unauthenticated service. The proxy prevents cross-origin browser mutations, but is not a replacement for authentication. The cloud configuration must remain closed until identity is configured.

Trade-offs: no Redis, queues, file storage, multi-tenancy or provider-specific scraping in MVP. Analytics calculate from non-archived, non-merged jobs. Applied means an applied date exists; response rate means a recorded response date divided by submitted applications. The week begins Monday, using the API server calendar date. Source analytics use the primary source, avoiding double-counting syndicated postings.

The optional WebMCP `list_saved_jobs` tool is read-only and uses the same API as the visible list. It is feature-detected, input-validated and unregistered when its component unmounts. Unsupported browsers keep the normal UI; no agent tool is required to use the application.

## API conventions

| Endpoint | Behavior |
| --- | --- |
| `GET /jobs` | `items`, `total`, `page`, `page_size`; filters and sort are applied on the server |
| `POST /jobs` | Creates the job, initial application/event and original evidence atomically |
| `GET /jobs/{id}` | Full record, sources, application history, pending duplicates and retained merged records |
| `PATCH /jobs/{id}` | Validates the combined existing/new record; evidence requirements cannot be bypassed by partial edits |
| `DELETE /jobs/{id}` | Soft archive; never removes source or application history |
| `GET /applications` | Paginated application records with job identity; accepts the job filters |
| `POST /applications` | Sets supplied fields on the automatically-created application for a job |
| `PATCH /applications/{id}` | Saves changes and appends an audit event; unchanged saves add no event |
| `GET/POST /companies` | Company directory; normalized names are unique |
| `GET/POST /documents` | Version metadata only, no file upload |
| `GET /sources` | Sources discovered through imports |
| `GET /duplicates` | Pending review records with explicit matching reasons |
| `POST /duplicates/{id}/merge` | Requires `keep_job_id` from the pair; locks both records in PostgreSQL |
| `POST /duplicates/{id}/dismiss` | Records the decision that the jobs differ |
| `GET /analytics/summary` | Dashboard metrics, groupings, recent jobs and follow-ups |
| `GET /meta` | Supported status and assessment vocabularies |

Search is a case-insensitive, escaped title/company/location substring. Filters include state, region, postcode, category, source (including retained sources), tri-state WHV, specified work, March fit, priority, application status, posted/discovered date ranges and archive state. `submitted=true` includes all jobs with an applied date; `offers=true` includes Offer and Accepted, matching dashboard links. Sort values are `newest`, `oldest`, `priority`, `suitability` and `applied`. Pages start at 1 and allow 1–100 records.

Known client errors return 404, 409 or a sanitized 422 field/message list. Unexpected errors return a generic 500; only the exception class is logged, avoiding SQL/mailbox/token payloads. URLs must be HTTP(S), without embedded credentials. The API does not retrieve source/job URLs.


## Evidence interpretation and creation audit

Evidence interpretation derives a bounded literal recruitment identity from an explicit confirmation sentence without modifying the stored observation. The derived view is shared by matching, job creation and the safe-transition policy. It cannot confer connector trust on conflicting historical captures. Automatically created job drafts audit their initial Not reviewed event with the source evidence, system actor and versioned creation rule; later approvals have separate rule provenance. Public job input cannot supply this internal creation context. Existing immutable events are retained unchanged.

The Gmail observation boundary handles one presentation-only compatibility case: legacy numeric-account links and newer explicit-mailbox links may identify the same message. The comparator validates both generated locators against the same mailbox namespace and message identifier; all non-URL fields remain exact comparisons. The original locator is immutable, and only a fresh verified run gains a new run/evidence trust association. This is not a general URL normalization or a relaxation of content conflicts.

## Infrastructure validation boundary

The local automatic-sync runtime adds a fourth, isolated service. It shares the business logic and encrypted Gmail store with the API, while browser profiles and short-lived authentication controls live in private named volumes outside source code.

```mermaid
flowchart LR
  UI[Next.js Sources / Sync] --> API[FastAPI controls and reports]
  API --> DB[(PostgreSQL runs, leases, evidence)]
  W[Long-running sync worker] --> DB
  W --> G[Gmail readonly API]
  W --> P[Dedicated persistent Chromium profiles]
  P --> H[Fixed account-history pages]
  W --> R[Existing staging and deterministic reconciliation]
  R --> DB
  U[User interactive login] --> V[Loopback authentication viewer]
  V --> P
```

Provider failures are isolated by durable leases, sanitized status and retry/backoff. Authentication runs in a separate helper so an awaiting login does not block mailbox checks. Historical runs stage bounded pages before chronological reconciliation. Run/evidence associations support honest completeness reports; multiple source records can link to one immutable ApplicationEvent. Only internal connector-verified deterministic rules can claim system provenance; public imports retain review. Unknown dates, fields and legal eligibility are never filled from assumptions.

Worker shutdown is cooperative: SIGTERM stops further ticks after the current bounded operation, then terminates the authentication helper. The helper checks its stop flag between browser operations and closes the persistent Chromium context before exiting. This avoids interrupting Playwright's execution context during cleanup. Compose allows 90 seconds for shutdown, including up to 60 seconds for helper cleanup, and uses a stable worker hostname for the single local browser-volume owner. This does not make one profile safe for concurrent workers. Orphan profile locks require operator verification that their former owner is gone; no automatic lock deletion is implemented.

The worker evaluates repository-owned DOM readers in a local scope. It inserts no script elements, changes no page globals and does not disable CSP or Trusted Types. Both authentication verification and collection share a ten-second initial render check: only unsupported empty DOM is retried, explicit empty history is accepted, and late login redirects or active challenges stop collection. Unknown markup remains a failure after that bound. This avoids treating an unloaded SPA as an empty account or misreporting a CSP failure as network downtime.

One shared occurrence-date policy governs transition validation, canonical-event linking and historical ordering. Explicit message/event timestamps date their observations; a platform application date dates Applied only. It cannot date a later provider state. Unknown later dates remain unknown and are ordered after dated observations for review, without storing an invented timestamp.

Linux Docker authentication uses Xvfb/x11vnc/noVNC with mandatory temporary VNC authentication and loopback host binding; native Windows opens the owned Chromium window. Browser password saving and clipboard are disabled. The browser image is larger than the API image, a deliberate cost of local persistent-session support. It remains local only: deploying the existing cloud Terraform does not expose the viewer or establish remote browser synchronization. No employer/ATS APIs are assumed to expose personal application history. Generic providers remain manual semantic imports until a concrete account-history connector exists.

When an owned provider profile is refused, an explicitly authorized agent can still capture rendered history from the owner's existing ordinary browser and replay only those bounded visible record fragments through the same read-only adapters. This finite verification/import path does not copy credentials or cookies, authenticate the worker, or mark a scheduled source healthy. Public/manual imports still use the existing proposal-review boundary. In the real verification workflow, private fragments and controlled reconciliation scripts stay outside the checkout; they are not a new background-browser bridge. See [platform verification boundaries](platform-import.md).

The optional [native browser bridge](browser-bridge.md) adds direct delivery from the existing extension to a per-user native host. A fixed local Docker socket carries framed, bounded capture data into `app.browser_bridge`, which reuses `stage_event`. Transport runs and unverified run/evidence links retain capture identity and provenance without changing canonical state or the separate provider's authentication health. There is no new network endpoint or migration. This first checkpoint replaces file handoff; scheduling and real Chrome permission/install checks remain separate gates.

The `Quality` workflow runs database tests against a disposable PostgreSQL 16 service and separately builds the production Compose stack. `scripts/verify_compose.py` checks startup migrations, SQL connectivity, API health, the frontend API proxy, seed idempotency and retained job/application/history/import data after container restart, recreation and `compose down`/`up`. It never deletes the named database volume. The browser job then runs Chromium workflows against the production containers. Test fixtures must never target a personal database.

Hosted Linux runner results and local Windows Docker results are recorded separately in [validation.md](validation.md). A passing remote container job does not establish that a local WSL installation works. Cloud deployment remains manual; no Azure resources are provisioned by the quality workflow.

## Staged ingestion

The additive migration `1a09a2fe3a73` follows `c575b5caae34`; the original schema is unchanged. `import_batches` stores exact submitted content and format. `import_items` stores per-advertisement originals, extracted JSON, warnings, status, revision and resulting job foreign key. A unique batch/position constraint preserves ordering; batch, status and resulting-job indexes support queue access.

`import_parser.py` performs offline, deterministic extraction. `import_review.py` validates partial drafts and checks existing jobs (including archived records) and pending batch peers. `import_api.py` handles staging, edits and transactional decisions. `import_history.py` handles optional export restoration. Existing job creation now supports joining the caller's transaction; ordinary job CRUD behavior is unchanged.

Review is separate from ingestion. Unknown facts remain absent, and imported legal eligibility claims never become assessments automatically. A batch retains the exact CSV/text/export even when a per-row CSV original is represented as JSON. User corrections never replace the captured original. The job-advertisement parser remains local and deterministic, without an LLM service, credentials or scraping. The separate optional Gmail adapter uses supported Google APIs and server-side encrypted credentials.

PostgreSQL locks the batch during approval and each item during editing. Approval refreshes each item before checking its revision. Completed items are skipped on retry, preventing duplicate jobs within a batch; independent submissions still go through matching review. Errors roll back all decisions in a request. SQLite is a development fallback and does not provide PostgreSQL's row-lock concurrency guarantees. Cross-batch simultaneous approvals are not globally serialized; normal duplicate review remains available.

Attaching evidence preserves the existing application's authority. Separate imports append an explicit review audit event. Optional history restoration records an immutable snapshot with original event identities/times and validated application fields; it does not backdate new events. Export is intentionally not a replacement for PostgreSQL backups.

| Endpoint | Behavior |
| --- | --- |
| `POST /imports` | Stage `format` + `content`; returns extracted items and review issues |
| `GET /imports?page=1` | Newest batches, 20 per page; omits original batch contents |
| `GET /imports/export` | Portable JSON job/application/source export |
| `GET /imports/{batch_id}` | Resume drafts; recompute validation and duplicate context |
| `PATCH /imports/{batch_id}/{item_id}` | Save partial `fields` with expected `revision`; original is immutable |
| `POST /imports/{batch_id}/approve` | Atomic `decisions`: import, attach to a matching job, or skip; explicit warning acknowledgement and optional history restoration |

The `attention` job filter supports `Previously reviewed`, `Previously applied`, `Previously rejected`, `Follow-up this week` and `Possibly expired`. Filtering happens before pagination. Returned jobs carry explanatory `attention` strings. Rejection/repost context is presented during import review; no advertisement is automatically rejected or marked expired.

Personal-scale trade-off: matching still scans saved jobs, and batch review repeats that work per item. The 100-item cap bounds typical usage but is not a large-dataset performance guarantee. Next steps are indexed candidate retrieval, exporter-specific adapters and incremental/background extraction if actual volume warrants them. Add future ingestion adapters at the parser boundary and continue producing drafts rather than bypassing approval.

Gmail identity interpretation is separate from captured metadata. A complete literal board receipt may derive a provider-scoped advertisement ID and role title, then match an existing saved source; it cannot supply a missing employer. Original inputs remain immutable, and canonical system history records the interpretation and approval rules separately. This keeps cross-source receipt reconciliation independent of the optional native browser transport, which currently stages evidence without granting connector verification or canonical approval. See [Gmail boundaries](gmail-integration.md#board-receipt-identity-without-an-employer-guess) and [native bridge](browser-bridge.md).


## Optional ordinary Chrome collector

Version 1.2 adds a separately selected ordinary-Chrome collector using per-source optional website permission, a durable per-provider queue and the existing database scheduler/reconciliation. The Docker worker continues to own Gmail and unchanged browser sources. Manual captures cannot claim system approval; leased native batches use the shared policy and preserve original capture/occurrence times. See [trust boundary, limits, setup and actual verification gates](browser-bridge.md#optional-background-collector). Real background activation is separate from synthetic test results and the earlier manual transport proof.
