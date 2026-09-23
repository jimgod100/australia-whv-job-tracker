# Architecture

```mermaid
flowchart LR
  Browser[Browser / Next.js React] --> Proxy[Next.js same-origin API proxy]
  Proxy --> API[FastAPI routes + validation]
  API --> Services[Job / application / duplicate services]
  Services --> ORM[SQLAlchemy repositories]
  ORM --> DB[(PostgreSQL)]
  Manual[Manual / copied advertisement] --> API
  Future[Future feed / email adapters] -. reviewed events .-> Services
```

The Next.js frontend uses reusable feature components. FastAPI owns validation and all business rules. SQLAlchemy issues parameterized queries. Alembic owns the schema; application startup never calls create_all. SQLite is an optional development/test fallback, not the production target.

Each job has exactly one application; every application edit appends an immutable event. Each imported advertisement has independent source evidence. Potential duplicates are review records, not deletion instructions. A merge copies evidence to the survivor and archives the other job while retaining its application and history. Survivor fields and application remain authoritative; the detail view exposes retained records so conflicts can be reviewed.

No automated legal determination is made. Regional location alone has no effect on eligibility. Confirmed assessments require a visa subclass, postcode, reason, source and assessment date. User-entered confirmation does not independently verify authenticity. The app does not calculate qualifying visa days.

March suitability is a transparent user classification with a mandatory explanation. No opaque priority scoring. Unknown and false remain distinct for visa acceptance, transport and accommodation.

Initial duplicate detection combines canonical URLs, source-scoped external IDs, normalized titles, company/location similarity and posting date context. A personal-scale candidate scan favors recall over indexing complexity. At larger scale, use PostgreSQL pg_trgm candidate retrieval and a background review queue. Source URLs and IDs are intentionally not globally unique: preserving duplicate submissions is a requirement; evidence indexes support later retrieval. Company normalized names, source names and application job IDs are unique.

Raw copied advertisements are stored as text and never interpreted as HTML or executable instructions. The ingestion boundary does no network fetching. Future email adapters return proposed, idempotent events keyed by provider message ID; uncertain matches must be reviewed before applying status changes.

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

Known client errors return 404, 409 or a sanitized 422 field/message list. Unexpected errors return a generic 500 response and are logged on the server. URLs must be HTTP(S), without embedded credentials. The API does not retrieve these URLs.
