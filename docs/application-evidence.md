# Application evidence and review

External sources provide **evidence and proposals**, not canonical application state. Public/manual captures require explicit review. Connector-verified worker inputs may take the bounded automatic path described in [automatic-sync.md](automatic-sync.md), recording `system` and a deterministic rule/version. The owner can also review directly or expressly delegate review to an agent. No connector submits applications or accepts a job offer.

On 30 September 2026 the owner explicitly delegated real Sent-email selection and approval. Seven clear historical applications were approved through the existing API, with that authorization noted in each local Job. This delegation does not fabricate missing advertisement facts or convert form requests, follow-up replies or unrelated notifications into applications. Revision/snapshot validation and immutable evidence/history still apply.

## Persistent records

The additive Alembic revision `5b2b812423a4` creates `external_application_events`. Existing Job, Application, ApplicationEvent and import records are unchanged. A unique `(provider, provider_event_id)` prevents repeated captures from creating duplicate evidence. Gmail IDs are namespaced with a mailbox hash; platform IDs are deterministic hashes of visible identifying fields and status. Thread IDs, provider URLs, occurrence/capture/review times, inert excerpts, bounded metadata, proposals, matching reasons, candidate jobs and resulting canonical event IDs are retained.

Captured content is immutable on re-import. A changed upstream status requires a distinct provider event; it never rewrites already reviewed evidence. Match/review revisions reject stale edits. Review statuses are `needs_match`, `needs_review`, `pending`, `approved` and `dismissed`. Dismissal retains evidence.

## Matching

Strong signals are exact canonical job URLs, source-scoped external job IDs, an already approved email thread, or normalized company **and** title evidence. Employer domains can support the company signal when an existing Company website matches. Subject phrases can supply explicit company/title signals. Date proximity is an explanation, never sufficient identity proof.

A unique strong candidate receives High confidence. Multiple strong candidates require selection; a weak title/company/domain signal is only a candidate suggestion. No opaque numeric score or arbitrary tie-breaker is used. Archived/merged jobs cannot receive new approvals; select the surviving active record. Matching scales with the personal job dataset, not a global search index.

Complete board receipts can also match the exact saved Backpacker job ID and normalized role title across sources, under the bounded [Gmail identity rule](gmail-integration.md#board-receipt-identity-without-an-employer-guess). Missing employer metadata stays missing; this rule cannot create a Job on title alone. Original observations remain immutable, and system history records the identity and approval rules separately.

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

Optional native-browser delivery follows the same proposal boundary as manual imports. Its `browser_capture` run records transport identity, original page URL and capture time; it cannot supply a system reviewer or establish provider authentication. [Bridge setup and actual verification](browser-bridge.md) distinguish this direct transport from verified automatic reconciliation.

External payloads cannot supply arbitrary Application fields, SQL instructions or legal eligibility. Approval accepts only bounded application dates, method and document metadata. Email/page content is plain text, never rendered as HTML or passed to an instruction-following model. Metadata keys are explicitly allowlisted. Import/evidence exports contain personal data; keep them private. Full database backups remain the recovery mechanism; the older job-only export does not back up the evidence queue or Gmail credentials.

## Approval actor provenance (2 October 2026)

Revision `a812c4e7b901` added nullable `review_actor` and `review_note`. Revision `c94e18b276a0` additionally permits `system` in the database, requiring a structured rule and version 1. Public approval request schemas still accept only `user` or `delegated_agent`; clients cannot claim a system actor. Browser approvals explicitly send `user`; delegated approvals require a nonblank, inert authorization note. The internal system decision records its rule/version in external evidence and new immutable ApplicationEvent metadata.

Example delegated approval request (fictional context):

```json
{"revision":1,"status":"Applied","fields":{},"review_actor":"delegated_agent","review_note":"Owner explicitly delegated review of this fictional evidence."}
```

This bounded field declares execution provenance within the existing trusted single-user API boundary; it is not cryptographic identity or proof that authorization occurred. It does not provide a public impersonation-resistant identity system. Legacy clients that omit actor retain the existing direct-user default; automation must send `delegated_agent` explicitly.

The migration never assigns a human actor to old approvals. NULL remains NULL in storage and approved API projections show `legacy_unknown`. The UI says **Reviewer unknown (legacy)**. Old ApplicationEvents, including their original wording, remain unchanged; their historical description alone must not be taken as proof of a personal button click. The seven previously delegated real approvals remain intact with unknown structured legacy provenance. New approvals record the actual declared actor prospectively.

Dismissals retain their existing review timestamp and revision; actor fields describe approvals, not a retroactive actor claim for every action. Multiple external records can point to the same canonical `resulting_application_event_id` when provider identity, explicit status and exact milestone date agree. Reconciliation never edits that prior event. A historical worker run stages all bounded pages before applying dated observations chronologically; uncertain dates cannot create an invented sequence. Automated provenance and migration tests use fictional records and disposable databases only.

An explicit platform application date supports an Applied milestone only. It is not the date of a later rejection, interview or offer. The worker leaves such undated later observations in review and sorts them after dated history, preserving the original status and application-date fields. A known application date therefore cannot fabricate chronology or link an undated rejection to an existing dated milestone.
