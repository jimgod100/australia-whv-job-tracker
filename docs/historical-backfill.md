# Historical application reconciliation

The first requested Gmail range is the **last 180 days**, selected explicitly on 2 October 2026. Sources / Sync supports 30/90/180/365 days, a custom start date and explicit full available scope up to ten years. Each request has a maximum of 2,000 distinct records (default 500). Provider evidence enters ExternalApplicationEvent staging and existing matching/reconciliation before any canonical update. Import time and original occurrence time remain separate. Reaching a record, page or scroll ceiling is partial coverage, not proof of completeness.

## Collection and report semantics

Gmail combines Sent attachment/intent searches, application confirmations and employer-response searches, existing company domains and literal role titles. Previously approved threads from the same verified mailbox are read with the same field mask so archived replies can be included. A one-day query overlap handles calendar boundaries; exact UTC timestamps enforce the requested start and frozen run-start end. The connector allows at most 500 list pages, 50 known threads and the requested distinct-message budget. No raw MIME, body payload or attachment bytes are requested. Duplicate Gmail message IDs are skipped across strategies before another message fetch.

Historical runs stage collection first and reconcile exact dated observations in occurrence order. Unknown dates remain unknown. System reconciliation requires unchanged connector-verified original evidence; an existing event ID with conflicting content cannot gain automatic approval. Explicit application intent plus literal company/title can create a job with unknown location and eligibility. Incomplete metadata remains unmatched. SEEK/Indeed/Backpacker runs cover bounded accessible account history; generic semantic records remain an explicit manual import.

Reports retain every run and evidence association. The aggregate uses each provider's latest historical run and counts distinct matched Job IDs across sources; unmatched evidence is not counted as a discovered unique application. Per-run reports include matched existing jobs, new jobs, automatic approvals, linked lifecycle evidence, needs_review, needs_match, duplicates and limit flags. These counts expose remaining uncertainty rather than claiming every keyword hit is a submitted application.

## Verified local backup before changes

On 2 October 2026 at 19:52 Asia/Taipei, `pg_dump -Fc` created a local pre-sync backup outside the repository. Windows ACLs restrict it to the current user, SYSTEM and Administrators. The backup was restored successfully using `pg_restore --no-owner --no-privileges` into a separate local PostgreSQL 16 database. Restored migration: `a812c4e7b901`; counts matched the source: 54 jobs, 54 applications, 107 ApplicationEvents, 26 external events and 62 source-evidence records. No backup, private content or identifiers are tracked by Git.

To reproduce with your own configured database/container, use an explicit path outside the repository:

```sh
docker compose exec -T postgres sh -c 'umask 077; pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/pre-sync.dump'
docker cp <postgres-container>:/tmp/pre-sync.dump /private/backups/pre-sync.dump
# Verify recovery in a separate empty database, never overwrite the personal database.
pg_restore --no-owner --no-privileges --dbname=<disposable-restore-database> /private/backups/pre-sync.dump
```

Protect the host backup directory and file from other users. This PostgreSQL backup does not contain encrypted Gmail credentials or browser sessions; preserve those private stores separately when preparing full recovery. Do not upload these stores to GitHub or use them in CI.

The foundation checkpoint above predates personal migration and import. A refreshed **74,040-byte** custom-format backup was completed on **3 October 2026 at 02:58:32 Asia/Taipei** before the additive upgrade. Restoring it into a separate PostgreSQL 16 database again reproduced `a812c4e7b901` and all five baseline counts. The personal database was then upgraded to `e32849a5d671`; before/after row fingerprints confirmed every original job, application, immutable history and source-evidence row was preserved. Original external-evidence input fields were also preserved; reconciliation may update their review metadata.

## Real account checkpoint — 3 October 2026

Authenticated visible account history was captured through the user browser and replayed through the repository's unchanged read-only DOM adapters. No cover-letter column, password, cookie or browser storage was copied. The resulting connector observations were staged/reconciled into the backed-up personal database:

| Provider | Visible evidence imported | Matched applications | New Jobs | Automatic approvals | Needs review / match |
| --- | ---: | ---: | ---: | ---: | ---: |
| SEEK | 4 | 0 | 0 | 0 | 0 / 4 |
| Indeed | 2 | 2 | 2 | 0 | 2 / 0 |
| Backpacker Job Board | 11 | 0 | 0 | 0 | 0 / 11 |

Each run explicitly records `visible_dom_replay=1`. This finite account-history import does **not** establish that an owned persistent worker profile is authenticated. Source health was deliberately left unchanged. SEEK's visible Next control was disabled; no additional history page was verified. Indeed's yearless dates stay unknown. Backpacker supplies no company; Sent/Viewed/Deleted remain distinct and Deleted is not rejection.

Replaying the same 17 observations through the same historical runs created **zero jobs, zero evidence and zero canonical changes**, with all five entity counts unchanged. Both newly created Indeed jobs retain unknown WHV acceptance, postcode, specified-work eligibility and March suitability; their application dates remain unknown and current status remains Not reviewed.

The real Gmail worker completed collection and reconciliation on **3 October 2026 at 21:56:42 Asia/Taipei**, covering **5 April 2026** through the frozen run-start cutoff **2 October 2026 at 19:00:05 UTC**. It used 24 frozen strategies and a 2,000-distinct-message limit. Its durable cursor resumed after transport failures, worker recreation and a stopped Docker Engine. The completed run reports **286 unique evidence records, 268 newly staged records and 164 duplicate hits skipped**, with no collection limit reached. This proves coverage of the configured searches and known-thread reads, not discovery of every possible job-related email.

Gmail's report identifies **7 existing Job matches, 0 new Jobs, 0 automatic approvals, 0 new lifecycle links, 11 needs_review and 268 needs_match**. Existing approved thread evidence remains approved. A same-run reconciliation repeat produced zero new Jobs, approvals or lifecycle links, with all five entity counts unchanged. This repeat checks reconciliation idempotency; it is not described as another remote full-range Gmail scan.

Across the four latest historical runs, the report contains **303 evidence records, 9 distinct matched Jobs, 7 existing Jobs, 2 newly created Indeed Jobs, 13 needs_review and 283 needs_match**. Matched Job IDs measure identified application records; they do not count every unmatched email as a submitted application. Automatic state changes in these runs total zero. Missing literal company/title, incomplete dates and insufficient intent account for unresolved records and are never invented.

After collection, every original **54 Jobs, 54 Applications, 107 immutable ApplicationEvents and 62 SourceEvidence rows** retained its original row fingerprint; all **26 original external-evidence input records** matched the separate backup restore. Current totals were 56 Jobs, 56 Applications, 109 ApplicationEvents, 311 external events and 64 SourceEvidence. The only added canonical rows are the two conservatively created Indeed Jobs and their initial Not reviewed history. Later scheduled runs may add new evidence, so these totals are a dated checkpoint.

On reconnecting on 4 October Asia/Taipei, Docker Engine was stopped. Starting Docker Desktop and the existing Compose project restored all four healthy services and original volumes. The overdue Gmail schedule automatically started a **scheduled** run without a Sync now request. Stopping/starting only sync-worker during this real run preserved its identity, original start, frozen scope, budget and previously seen message IDs. It completed at **02:49:40**: 16 evidence records seen, 4 new, 32 duplicate hits skipped, 13 out-of-range messages skipped, no limit reached and no canonical changes. The next check was persisted at **03:09:40**, exactly twenty minutes after completion. Its overlapping range and seven approved-thread reads reused existing message identities rather than duplicating records. These are actual remote Gmail reads, distinct from the same-run reconciliation repeat above.

A second ACL-protected **135,464-byte** post-sync backup was restored into another separate PostgreSQL 16 database. Its migration head and eight table counts matched: 56 Jobs, 56 Applications, 109 ApplicationEvents, 315 external events, 64 SourceEvidence, 5 SyncRuns, 319 run-evidence associations and 4 source states. The original pre-upgrade backup was retained. Post-scheduled fingerprints again confirmed all original canonical rows and external-input fields were unchanged. Credential stores and browser profiles are separate from PostgreSQL backups and were not copied or published.

## Conservative identity follow-up — 4 October 2026

A read-only comparison against the earlier 100-record local research export found 47 known Gmail message identifiers, 45 overlaps with current collected evidence, and 12 overlaps associated with more than one research job. These are identity hints, not verified application counts. No research-export status or eligibility claim was imported automatically. Confirmation mail job IDs also lacked matching saved advertisement sources; they did not supply missing company names.

A separate restored private PostgreSQL database replayed 272 connector-verified Gmail observations using the additional literal-confirmation rule. It created zero Jobs, approvals or lifecycle links, preserved all 109 existing history rows and all 315 original external inputs, and repeated with zero new canonical changes. The one real literal confirmation already had a conflicting earlier saved observation and was not connector-verified, so it correctly stayed in review. This does not claim that the new template rule automatically approved a real application. Future unchanged verified confirmations have synthetic and packaged Docker coverage; unresolved real captures still need reliable identity or review. The personal database was not replaced by the restore.

A subsequent single-message read-only check isolated that apparent conflict: subject, direction, metadata, excerpt, thread, timestamp, sender and recipients all matched exactly; only the older numeric-account URL differed from the mailbox-aware generated URL. The compatibility fix accepts this alias only after verifying exact Google HTTPS host/path/message and the mailbox-selector hash. The original capture remains unchanged. On the separate restore, this fresh observation produced one new Job and one system Applied event, preserved the 315 original inputs and 109 existing history rows, and repeated with zero canonical additions. The packaged worker independently passed the same real capture on a second restore. Unknown application date and visa eligibility remained unknown.

The second real scheduled Gmail run completed on **4 October at 16:02:59 Asia/Taipei**, having resumed the original 03:09:41 run across Engine downtime. It saw 16 records, skipped 36 duplicate hits and 13 out-of-range messages, created no new evidence or canonical changes, and persisted the next check twenty minutes later. After a fresh ACL-protected backup and verified separate restore, a new historical recheck was requested at **16:18:29**, starting at **16:18:37** from the original **5 April** start. Its cutoff is the new run's actual start, not the first run's earlier cutoff. This recheck performs fresh Google reads to verify legacy link aliases; it is not a relabeling of previous run associations. Completion and resulting personal approvals are not claimed at this checkpoint.

## Completed personal recheck — 5 October 2026 audit

The recheck completed on **4 October at 16:57:57 Asia/Taipei**, retaining the **5 April** start: **291 unique evidence / 1 newly staged / 440 duplicate hits skipped / 0 out-of-range / no limit reached**. Fresh connector verification produced **one new Job and one system Applied**, with zero new lifecycle links. The Gmail report identifies eight distinct Jobs, seven already existing, two records requiring review and 281 requiring a match. Across the latest four historical runs the UI reports **10 distinct identified applications / 7 existing Jobs / 3 created Jobs / 4 requiring review / 296 requiring a match**. Unmatched messages are not counted as submitted applications.

The personal-database audit verified both new immutable history rows (initial Not reviewed and Applied) retain system actor, version 1, their separate creation/approval rules and literal identity provenance. The application date is still unknown; WHV acceptance, specified work and March suitability remain unverified. Older connector-verification flags and all 316 original inputs remain unchanged; all preceding 56 Jobs / 56 Applications / 109 history / 64 source rows retain their fingerprints. A same-run reconciliation repeat produced no new jobs, approvals, links or entity rows. Current canonical totals are **57 Jobs / 57 Applications / 111 history / 65 SourceEvidence**, a dated checkpoint rather than a frozen future total.

Protected PostgreSQL backups taken before the two reader upgrades were restored independently, with matching migration head and all eight table counts. They are outside Git. Actual owned-profile checks now report SEEK/Indeed login required and Backpacker an active challenge; these separate worker sessions remain unverified. The finite 17-record ordinary-browser import above remains valid and is not relabeled as unattended synchronization.
