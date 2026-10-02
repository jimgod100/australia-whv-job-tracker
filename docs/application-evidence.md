# Application evidence and review

External sources provide **evidence and proposals**, not canonical application state. An explicit approval decision changes an Application. The owner can review directly or expressly delegate evidence review, company/role selection and approval to an agent without confirming every record again. Neither ordinary synchronization nor platform capture applies, rejects or accepts a job automatically.

On 30 September 2026 the owner explicitly delegated real Sent-email selection and approval. Seven clear historical applications were approved through the existing API, with that authorization noted in each local Job. This delegation does not fabricate missing advertisement facts or convert form requests, follow-up replies or unrelated notifications into applications. Revision/snapshot validation and immutable evidence/history still apply.

## Persistent records

The additive Alembic revision `5b2b812423a4` creates `external_application_events`. Existing Job, Application, ApplicationEvent and import records are unchanged. A unique `(provider, provider_event_id)` prevents repeated captures from creating duplicate evidence. Gmail IDs are namespaced with a mailbox hash; platform IDs are deterministic hashes of visible identifying fields and status. Thread IDs, provider URLs, occurrence/capture/review times, inert excerpts, bounded metadata, proposals, matching reasons, candidate jobs and resulting canonical event IDs are retained.

Captured content is immutable on re-import. A changed upstream status requires a distinct provider event; it never rewrites already reviewed evidence. Match/review revisions reject stale edits. Review statuses are `needs_match`, `needs_review`, `pending`, `approved` and `dismissed`. Dismissal retains evidence.

## Matching

Strong signals are exact canonical job URLs, source-scoped external job IDs, an already approved email thread, or normalized company **and** title evidence. Employer domains can support the company signal when an existing Company website matches. Subject phrases can supply explicit company/title signals. Date proximity is an explanation, never sufficient identity proof.

A unique strong candidate receives High confidence. Multiple strong candidates require selection; a weak title/company/domain signal is only a candidate suggestion. No opaque numeric score or arbitrary tie-breaker is used. Archived/merged jobs cannot receive new approvals; select the surviving active record. Matching scales with the personal job dataset, not a global search index.

## Daily workflow

1. Open **Activity Inbox**. Filter needs review/matching/uncertain/approved/dismissed, provider, outgoing applications, employer updates or platform updates.
2. Inspect current status, proposed status, dates, excerpt and matching reasons. Open the source if the excerpt is insufficient.
3. Search and choose an existing job when the identity is ambiguous. **Create job draft** stages only known facts in Import & review; missing title/company/location/state must be supplied there. After importing the draft, match the evidence to that job.
4. Approve the displayed status and fields, or dismiss. Unshown dates remain unchanged. A reply/viewed event may append evidence while retaining the current status.
5. Inspect Job Detail → Evidence timeline for provider IDs, captured/reviewed dates and the linked canonical history event.

Batch approval is restricted to High-confidence pending proposals without conflicting existing field values or terminal-state regressions. Each selection explicitly displays its proposed status and fields. The backend locks and validates every event and application; one stale/unsafe proposal rolls back the whole batch. Two selected events for the same application may conflict after the first proposed change; review those individually.

Single-event approval deliberately allows a reviewer to override a proposal or resolve a historical conflict. The UI displays existing state before approval. An application changed since matching must be matched again to capture a fresh snapshot. No history event is updated or deleted.

## Historical dates

Backfill accepts explicit older dates. A new ApplicationEvent records field differences, provider/message/thread identity, original occurrence, capture time, review time and a historical-backfill marker. The prior history remains unchanged. Missing dates stay missing; interview invitations do not set today's date as an interview date. Visible date-only platform values are stored as metadata, without inventing a time or timezone.

## API

| Route | Behavior |
| --- | --- |
| `POST /activity/import` | Stage 1–100 bounded external events, idempotently |
| `GET /activity` | Paginated review/provider/direction/type filters |
| `POST /activity/{id}/match` | User-selected job and refreshed application snapshot |
| `POST /activity/{id}/draft` | Idempotent incomplete job draft; no canonical job creation |
| `POST /activity/{id}/approve` | Explicit status + fields, immutable history append |
| `POST /activity/{id}/dismiss` | Retained evidence with review timestamp/revision |
| `POST /activity/approve-batch` | Atomic explicit decisions, maximum 50 |
| `GET /jobs/{id}/timeline` | Canonical application history, discovery, sources and external evidence |

All routes use the existing backend authentication boundary. The default personal Compose setup binds to loopback; do not publish these endpoints or the frontend proxy without real user authentication. This phase does not enable a public feed or autonomous applications.

## Data boundaries

External payloads cannot supply arbitrary Application fields, SQL instructions or legal eligibility. Approval accepts only bounded application dates, method and document metadata. Email/page content is plain text, never rendered as HTML or passed to an instruction-following model. Metadata keys are explicitly allowlisted. Import/evidence exports contain personal data; keep them private. Full database backups remain the recovery mechanism; the older job-only export does not back up the evidence queue or Gmail credentials.

## Approval actor provenance (2 October 2026)

Revision `a812c4e7b901` adds nullable `review_actor` (20 characters) and `review_note` (1,000 characters). A database CHECK and request Literal restrict new approval actors to `user` and `delegated_agent`. Browser approvals explicitly send `user`; delegated approvals must supply a nonblank, inert authorization note. Single and batch decisions use the same validated schema. New immutable ApplicationEvent evidence metadata includes both fields and an actor-specific description.

Example delegated approval request (fictional context):

```json
{"revision":1,"status":"Applied","fields":{},"review_actor":"delegated_agent","review_note":"Owner explicitly delegated review of this fictional evidence."}
```

This bounded field declares execution provenance within the existing trusted single-user API boundary; it is not cryptographic identity or proof that authorization occurred. It does not provide a public impersonation-resistant identity system. Legacy clients that omit actor retain the existing direct-user default; automation must send `delegated_agent` explicitly.

The migration never assigns a human actor to old approvals. NULL remains NULL in storage and approved API projections show `legacy_unknown`. The UI says **Reviewer unknown (legacy)**. Old ApplicationEvents, including their original wording, remain unchanged; their historical description alone must not be taken as proof of a personal button click. The seven previously delegated real approvals remain intact with unknown structured legacy provenance. New approvals record the actual declared actor prospectively.

Dismissals retain their existing review timestamp and revision; the new actor fields describe approvals, not a retroactive actor claim for every action. Automated provenance and migration tests use fictional records and disposable databases only.
