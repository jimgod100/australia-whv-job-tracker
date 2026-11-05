# Verification report

Original local application checks were completed on **24 September 2026**. Infrastructure verification continued from `0c9979d` on **25–29 September 2026**, preserving the architecture and full Git history. Results below distinguish native Windows, local Docker and actual GitHub-hosted Docker execution.

## Original local checks (24 September 2026)

| Check | Actual result |
| --- | --- |
| Backend pytest, SQLite with foreign keys | **40 passed** |
| Same backend suite, real PostgreSQL 16.15 | **40 passed** |
| Ruff lint and formatting | **Passed**, 28 backend Python files formatted |
| mypy | **Passed**, 21 application source files |
| Vitest / Testing Library | **11 passed**, 3 files |
| Frontend ESLint, strict TypeScript and Prettier | **Passed** |
| Next.js production build | **Passed**, including `/imports` |
| Playwright Chromium, production standalone frontend + FastAPI + PostgreSQL | **7 passed** |
| Desktop import screen visual inspection / 390px responsive overflow assertion | **Passed** |
| PostgreSQL original migration → new head → original → head | **Passed** in a newly created disposable database; sentinel job, Applied state, CV metadata and both history events survived |
| Alembic schema drift check, SQLite and PostgreSQL | **Passed**, no new operations detected |
| Real PostgreSQL restart / persisted data | **Passed**; exact row snapshots matched for jobs, applications, events, source evidence, batches and import items |
| Runtime dependencies | `npm audit --omit=dev`: **0 reported vulnerabilities**; `pip check`: **passed** |
| Docker Compose configuration | **Passed** using official Compose v5.5.1 CLI |
| Docker Engine availability / service startup | **Unavailable**: `docker compose ps` could not connect to Windows `docker_engine` named pipe; no Docker service or installation found |
| Terraform format and validation | **Passed**, existing initialized Terraform 1.14.0 / AzureRM provider; no plan or apply |
| Git credential-pattern / sensitive-filename scan | **No findings** in 124 existing history text objects and the working source files scanned; no private keys, recognized provider tokens or tracked runtime DB/environment files found |
| Ignore rules | `.env`, `.env.*`, databases, dependencies, builds and Terraform state excluded; `.env.example` retained |

## What the tests cover

The original CRUD, filtering, application history, evidence, duplicate merging, dashboard, CORS and API protection checks remain in place. New tests cover:

- Invalid URLs, embedded credentials, whitespace and malformed ports/hosts.
- URL-only and unstructured advertisements remaining incomplete; no fetching or invented fields.
- Multiple advertisements, normalization, within-batch and saved-job duplicates, source-scoped external IDs, and explicit duplicate acknowledgement.
- Conflicting fields, malformed/duplicate CSV headers, column counts, quoted multiline CSV, invalid JSON and batch limits.
- Missing eligibility evidence; imported eligibility/WHV claims remain unverified.
- Atomic batch rollback, idempotent approval retry, stale revision rejection and immutable original whitespace.
- Attaching new evidence while retaining a rejected application's state and complete existing history.
- Optional application/source export restoration, preserved historical snapshots and rollback for invalid evidence URLs.
- Reviewed/applied/rejected/follow-up/possible-expiry filters; advisory expiry never changes status.

The seven browser workflows exercise:

1. Re-advertisement → previous rejection warning → explicit acknowledgement → attach evidence without changing status.
2. Multiple advertisements → persisted review batch → reload → batch approval → Applied → persisted application.
3. CSV upload → missing field → save correction → approval → conservative eligibility, plus a mobile overflow check.
4. Manual creation → application/CV/follow-up → search/filter → archive.
5. Dashboard, navigation and responsive layout.
6. Duplicate merge with both sources and the other application's history retained.
7. Missing-evidence rejection and cross-origin mutation denial.

Repeat runs initially encountered synthetic advertisements from prior runs, which the duplicate detector correctly flagged. Import browser fixtures now use independent UUIDs so isolation does not weaken duplicate detection. All final workflows passed. Test screenshots contain fictional data only.

## Infrastructure and GitHub verification (25–29 September 2026)

[Private repository](https://github.com/jimgod100/australia-whv-job-tracker). The original four commits, including `87ceacf` and `0c9979d`, were pushed without squashing or rewriting history. Browser creation used the existing GitHub account; Git over HTTPS successfully pushed the repository. The connector returned 404 for the new private repository, so actual workflow status and logs were inspected through the authenticated GitHub browser.

### Actual remote runs

| Run | Commit | Result |
| --- | --- | --- |
| [Quality #1](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/36084225160) | `0c9979d` | All four jobs passed; initial production Docker runtime, recreation persistence and 7 Chromium tests |
| [Quality #2](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/36084389962) | `bc4f926` | All four jobs passed in 4m 30s; expanded restart/recreation/down-up persistence and seed idempotency |
| [Quality #3](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/36409990800) | `86fb972` | All four jobs passed again after the GitHub documentation update |

The backend job executed `pytest -q` against SQLite (**40 passed**) and again with `TEST_DATABASE_URL` against a real PostgreSQL 16 service (**40 passed**). `alembic upgrade head && alembic check` passed with no schema drift. Ruff, formatting and mypy passed. Frontend lint, formatting, strict type checking, **11 Vitest tests** and the production Next.js build passed. Terraform format/init/validate and Compose configuration validation passed without deploying resources.

The remote browser job executed these commands against a new disposable Docker stack:

```sh
cp .env.example .env
docker compose up --build --wait
COMPOSE_SMOKE_DISPOSABLE=1 python scripts/verify_compose.py
docker compose exec -T backend python -m app.seed
# From frontend/: npm ci; npx playwright install --with-deps chromium
# E2E_BASE_URL=http://localhost:3000 npm run test:e2e
docker compose logs
docker compose down
```

The expanded smoke script executed SQL connectivity/migration-version checks, `alembic check`, two seed operations with an unchanged job count, `docker compose restart`, `docker compose up -d --force-recreate --wait`, and `docker compose down` followed by `docker compose up -d --wait`. After each lifecycle operation all services were healthy, the fictional sentinel job retained its Applied status, CV metadata and two history events, and the import draft remained pending. The total job count stayed unchanged. The frontend `/imports` page and `/api/jobs/{id}` proxy responded successfully. The named volume was retained during every persistence check. The original run #1 cleaned its disposable CI volume at the end; run #2 and the current workflow use `down` without volume deletion. No local database volume was deleted.

### Windows Docker installation

Windows 11 Pro 25H2, build 26200, x64 was inspected. `HypervisorPresent` was true; Virtual Machine Platform was enabled. The legacy WSL optional feature was disabled and the WSL package was missing. Processor virtualization flags reported false while a hypervisor was active; this is not sufficient evidence that firmware virtualization is unavailable.

Docker Desktop **4.91.0** was successfully installed from the official `Docker.DockerDesktop` winget package:

```powershell
winget install --id Docker.DockerDesktop --exact --source winget --accept-source-agreements --accept-package-agreements --override 'install --user --quiet --accept-license --backend=wsl-2'
```

The current shell did not inherit the new PATH, so verification used `$env:LOCALAPPDATA/Programs/DockerDesktop/resources/bin/docker.exe` directly and prepended that directory to PATH for Compose scripts. `docker --version` returned **29.8.0**; `docker compose version` returned **v5.5.1**. The first actual launch and `docker compose up --build --wait` failed because WSL was not installed.

The official `Microsoft.WSL` 2.7.13 installation was attempted with winget. The first non-elevated attempt failed with **0x80073d28**, requiring administrator authorization. The 25 September elevated attempt was cancelled at UAC. The 28 September elevated installation **succeeded with exit code 0 at 18:31 Taipei time**. `wsl --version` reported **2.7.13.0**, kernel **6.18.33.2-2**; `wsl --status` succeeded with default version 2. No reboot was required to start the Engine, and none was performed.

Docker Desktop then encountered inaccessible stale Windows AF_UNIX sockets in its runtime directories, matching the reported [Docker startup issue](https://github.com/docker/for-win/issues/15064). Normal `docker desktop stop --timeout 20` failed; `docker desktop stop --force --timeout 15` stopped the failed startup. After checking the paths and contents, the socket-only `docker-secrets-engine` and `Docker/run` directories under LOCALAPPDATA were renamed to dated `.stale-*` backups. No factory reset, Docker data-directory deletion or volume deletion was used. After relaunch, **`docker info` succeeded: Server 29.8.0, OS linux**.

### Actual local Docker execution (29 September 2026)

Docker Desktop restarted successfully without repeating the socket workaround. The real Windows-hosted Linux Engine reported **29.8.0**. Both application images built successfully. The backend build context initially included local mypy cache files; `.dockerignore` now excludes mypy, coverage, bytecode and egg metadata. After rebuilding, an in-container assertion confirmed `/app/.mypy_cache` was absent.

Executed from the repository root, with the installed Docker CLI directory on PATH:

```powershell
docker --version
docker compose version
docker info --format 'Server={{.ServerVersion}} OS={{.OSType}}'
docker compose build
docker compose up --build -d --wait --wait-timeout 180
docker compose ps
docker compose logs --tail 25 backend postgres
docker volume inspect australia-whv-job-tracker_postgres_data --format '{{.Name}} {{.Driver}}'
$env:COMPOSE_SMOKE_DISPOSABLE='1'
backend/.venv/Scripts/python.exe scripts/verify_compose.py
docker compose exec -T backend alembic current
docker compose exec -T backend alembic check
# From frontend/:
$env:E2E_BASE_URL='http://localhost:3000'
npm run test:e2e
```

| Local check | Actual result |
| --- | --- |
| Production build and first startup | Passed; frontend, backend and PostgreSQL all **healthy** |
| Clean database | PostgreSQL log showed initialization and `CREATE DATABASE`; API returned **0 jobs** before seeding |
| Migrations / SQL connectivity | `1a09a2fe3a73 (head)`; no new upgrade operations; PostgreSQL **16.15** |
| HTTP / service communication | API `/health` returned `{"status":"ok"}`; frontend `/imports` and same-origin `/api/jobs/{id}` passed |
| Named volume | `australia-whv-job-tracker_postgres_data`, local driver; retained throughout |
| Seed / duplicate protection | Both seed calls succeeded with unchanged job count after the second call |
| `docker compose restart` | Health, frontend proxy and persisted records passed |
| Forced container recreation | Health, frontend proxy and persisted records passed |
| `docker compose down` then `up` | Health, frontend proxy and persisted records passed; no volume deletion |
| Production Chromium E2E | **7 passed in 7.6s**, against the actual Docker frontend/backend/PostgreSQL |
| Browser inspection | Chrome opened `http://localhost:3000`; dashboard displayed the retained sentinel and demo jobs |

The identifiable sentinel was `Persistence smoke 26e1b3d0-adba-4e13-bc2a-4746b6f0bb3d` (job `9c3bf962-909f-445b-a7de-441d23d6edca`). Its Applied status, `CI-only` resume metadata and two history events survived every lifecycle check; the saved import item remained pending. Fictional demo/test data remains in the local volume for inspection. E2E-generated screenshot changes were restored to the curated README examples, avoiding unrelated generated changes in this infrastructure commit. All three services were left running for local use.

### Publication and security checks

Before pushing, all historical source blobs and tracked filenames were inspected for credential patterns, private keys, environment/database files and embedded credentials. Variable interpolation and explicit test/example passwords were reviewed separately. The 28 September recheck covered **133 history text blobs** with no recognized provider-token/private-key findings and no sensitive runtime filenames tracked. `.env`, frontend environment files and local databases were confirmed ignored. This is a targeted pattern/filename review, not a comprehensive security audit.

README and documentation links use repository-relative paths; all relative file targets checked exist. The dashboard screenshot and Mermaid architecture diagram were visually verified in the GitHub-rendered README. The repository description, folder structure and private visibility were verified on GitHub. The README now includes the actual clone URL and Quality badge. A fresh authenticated `git clone --no-checkout` from GitHub retrieved all five commits through `bc4f926`; `git merge-base --is-ancestor 0c9979d HEAD` passed. Git author metadata and fictional examples remain intentionally present.

The 25 September `npm audit --omit=dev` returned **0 runtime vulnerabilities**. The full audit reported two moderate development dependency entries (`vitest` and `@vitest/mocker`), with a suggested major-version upgrade; no automatic breaking dependency upgrade was made. CI also reports upstream Node-action/deprecation warnings. These warnings did not fail the recorded runs.

## Application Evidence Hub — 30 September 2026

Development continued from `da11d12` on `feature/application-evidence-hub`; main was preserved. All automated tests use fictional records and mocked Google responses. Controlled real Gmail verification was performed separately after CI, as recorded below. No email was sent/modified, no job application was submitted, and no paid cloud resources were deployed.

| Executed check | Actual result |
| --- | --- |
| Full backend suite, SQLite + foreign keys | **61 passed in 2.16s** after the multi-account fix |
| Full backend suite, real PostgreSQL 16 Docker service | **61 passed in 16.32s**, isolated disposable database |
| Ruff lint/format and mypy | Passed; 31 application source files checked |
| Vitest / Testing Library | **17 passed**, four files |
| ESLint / strict TypeScript / Prettier | Passed |
| Native production Next.js build | Passed, including Activity Inbox and Gmail callback |
| Real local `docker compose build` and `up -d --wait` | Passed; frontend/backend/PostgreSQL healthy |
| Container API health and frontend Gmail-status proxy | Passed; Gmail correctly disabled by default |
| Alembic inside the application container | `5b2b812423a4 (head)`; no new upgrade operations |
| Clean PostgreSQL migration and downgrade/upgrade | Passed against the disposable fixture database, without touching the retained app volume |
| Credential volume permissions | Non-root `tracker` owns the writable directory; mode **0700** verified after down/up |
| Chromium against the production Docker application | **12 passed in 8.0s**; real review → manual match → approve → canonical history/timeline |
| Platform adapters | Chromium synthetic SEEK/Indeed/Backpacker fixtures, repeat capture and hidden-record exclusion passed; unsupported page rejected |
| Screenshot inspection | Synthetic evidence-review panel rendered and visually inspected; old curated screenshots retained |

Commands executed:

```sh
# backend/; TEST_DATABASE_URL targets a separate disposable PostgreSQL container
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m mypy app
# Repeat pytest with TEST_DATABASE_URL configured to the fixture PostgreSQL database.
# Migration checks use DATABASE_URL pointing to that same disposable database.
alembic upgrade head
alembic check
alembic downgrade 1a09a2fe3a73
alembic upgrade head
alembic check
# frontend/
npm run lint
npm run typecheck
npm run format:check
npm test
npm run build
# repository root
docker compose build
docker compose up -d --wait --wait-timeout 180
docker compose ps
docker compose exec -T backend alembic current
docker compose exec -T backend alembic check
# frontend/ with E2E_BASE_URL=http://localhost:3000
npm run test:e2e
```

The first isolated database port attempt hit a Windows excluded port range; using an available loopback port resolved it. PostgreSQL tests via `localhost` suffered IPv6 connection fallback delays; the aborted run was not counted as a pass. Re-running via `127.0.0.1` completed the suite. The first Chromium adapter fixtures ran at an origin without Web Crypto and failed; the fixtures were changed to intercepted HTTPS pages, preserving the actual SHA-256 algorithm and assertions. The full rerun passed.

New coverage includes idempotent Gmail/platform imports, conservative outgoing/incoming proposals, explicit/unknown interview dates, unrelated negative wording, manual and ambiguous matching, stale approvals, batch rollback/safety, historical dates, immutable history, payload/HTML/URL validation, server-only encrypted tokens, OAuth browser binding/one-time state, refresh after storage restart, incremental pagination, disconnect evidence retention, recommendation provenance/evidence rules and incomplete email-derived drafts.

The branch was pushed and [PR #1](https://github.com/jimgod100/australia-whv-job-tracker/pull/1) opened against main without merging. [Quality #5](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/36718958015) passed all four jobs on `ec56fdd`. After additional reply/date/privacy hardening, [Quality #6](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/36720254962) passed all four jobs on `ac69cba`: **60 backend tests on SQLite (3.22s) and PostgreSQL (18.59s), 17 frontend tests, 12 Chromium tests (20.3s)**, lint/format/types/production build, PostgreSQL migrations, Terraform/Compose validation and real container lifecycle checks. These counts and persistence results were checked in the actual job logs, not inferred from workflow configuration.

A targeted scan before real OAuth setup of 150 tracked source files and 213 historical blobs found no recognized provider credential/private-key patterns or sensitive runtime filenames. Relative documentation targets all existed. This is a bounded pattern/filename scan, not a comprehensive security audit. Client credentials were subsequently configured only in the ignored local `.env`; they were not added to the repository.

A synthetic external proposal `b6e022a7-6705-419b-b23e-d7a5acc8b378` and linked pending draft `f2259aa4-1ab2-4356-9177-592b2ea3509e` retained exact record snapshots through local Compose restart and down/up. Re-import returned zero new records after both operations. Neither persistent volume was deleted.

The extended `COMPOSE_SMOKE_DISPOSABLE=1 python scripts/verify_compose.py` also passed locally and in Quality #6. It checked a matched, explicitly approved external event, its linked third immutable application-history entry and timeline provenance after restart, forced recreation and down/up. Seed calls remained duplicate-safe, repeated evidence import created no new record, and the credential directory remained private. The separately identified disposable PostgreSQL test container and its anonymous fixture volume were removed after testing; the application's `postgres_data` and `gmail_credentials` named volumes were retained. All three application services were left healthy for local use.

### Controlled real Gmail verification

After explicit user acceptance of Google's terms/data policy and authorization to configure the local OAuth client, a Google test project/app and localhost Web client were created. Gmail API was enabled without activating billing or the free trial. Client configuration and a generated encryption key were stored only in the ignored local `.env`; the user personally completed Google's test-app warning and read-only consent. The actual status endpoint returned `enabled=true`, `connected=true` and only `gmail.readonly`.

The controlled range was 14–22 September 2026, further narrowed with separate Sent application-subject and Inbox interview/rejection/confirmation queries. First sync examined **9 Sent messages** in one page and **12 Inbox messages** in two pages, creating **21 proposals**. Repeating all three pages examined the same 21 messages and created **0 new records**. All 21 real records remained `needs_match`; none was linked to a demo job or approved automatically. Occurrence/capture times and sanitized evidence are stored only in the local database. No personal message IDs, addresses, subjects, excerpts or credential values are included in this report or CI fixtures.

For a real refresh check, only the encrypted local access-expiry timestamp was set to zero (credentials retained), then `docker compose restart backend` and `docker compose up -d --wait` were executed. The subsequent identical Sent query succeeded, examined **9 messages**, created **0 records**, and the stored expiry advanced beyond the current time, confirming an actual Google refresh-token exchange after restart. The real 21 records remained present and unapproved; credential file/directory modes were 0600/0700. No email was sent, labelled, archived, modified or deleted.

At this initial sync checkpoint, real matching/approval was pending; it was subsequently completed under explicit user delegation as recorded below. Live authenticated platform markup remains unverified. The application volume now contains private mailbox evidence: do not run the destructive-table test fixtures, Compose smoke helper or demo browser workflows against this personal stack. Use a separate disposable stack/database for future tests.

Real verification exposed a multi-account browser issue in the original `/u/0` evidence link. A subsequent fix adds mailbox-aware capture/presentation links while preserving immutable captured URLs and provider IDs. All 21 older records received correct active-mailbox display links without database rewrites or new records. A real Chrome navigation confirmed the mailbox selector opened the intended second signed-in account. The fix adds a backend regression test and strengthens the timeline UI assertion; the SQLite suite passed **61 tests in 2.16s**, frontend **17 tests**, lint/type/format checks, and production Docker rebuild passed. The isolated PostgreSQL suite also passed **61 tests in 16.32s**. Quality #8 passed all four jobs on the preceding documentation commit `dbb13cb`; the link fix has a separate remote run.

[Quality #9](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/36725464880) passed all four jobs on the link fix `fd11473`: actual logs confirm **61 SQLite tests (3.91s)**, **61 PostgreSQL tests (18.63s)**, frontend tests/build/lint/types, migrations, infrastructure validation, Docker persistence and **12 Chromium tests**. No tests were disabled or weakened. The final publication scan covered **151 tracked files and 230 historical blobs**, with no recognized credential/private-key patterns or missing relative documentation links. Windows ACL inspection identified an inherited extra local read group on `.env`; the environment file and downloaded client JSON were then restricted to the current user, SYSTEM and Administrators, with protected ACLs verified. These local credential files remain outside Git history. Persistent app volumes and the 21 real unapproved proposals were retained; only explicitly disposable test containers/anonymous fixture volumes were removed.

### Real canonical approval under explicit user delegation — 30 September 2026

The user explicitly authorized the agent to select companies/roles and approve actual Sent application evidence without another per-record confirmation. Seven messages explicitly applying for named positions were matched to seven non-demo historical jobs through the existing REST API. Each approval set `Applied`, `Email` and the original sent date (19–21 September), and appended a linked immutable ApplicationEvent with historical-backfill provenance. A request for an application form and a follow-up reply were not treated as new submissions. Missing advertisement facts, employer WHV acceptance, specified-work eligibility and employer-confirmed commencement remain unknown. An employer's later immediate-start/location restriction was retained in local job notes rather than treated as acceptance.

Actual checks: all seven Job detail and timeline responses showed the correct status/date/history link; re-approving each event returned **409**; original captured IDs, URLs and excerpts and all pre-existing history entries were unchanged. `docker compose restart backend`, `docker compose build backend` and `docker compose up -d --wait --wait-timeout 60` succeeded. All three services became healthy after backend recreation, and all seven approvals/dates/history links persisted. Re-importing the seven original events returned **created=0**, with no additional history. The database retains **21 real events: 7 approved and 14 needs_match**. A real Chrome job page displayed Applied, the historical application date and linked Gmail canonical history after reload.

The real test exposed a URL-identity bug: Gmail message IDs are in the fragment, which generic URL normalization previously removed. The fix preserves Gmail fragments, declines mailbox-only URLs as job identities and recalculates source identity from retained original URLs instead of old cached canonical values. Regression tests use fictional Gmail IDs and verify distinct messages do not become duplicates or ambiguous matches. The local seven-job false-positive duplicate suggestions were recalculated without deleting jobs, evidence or application history. After correction, no such duplicate flags remained. The browser confirmed this alongside the approved timeline.

Local suites: **63 SQLite tests passed in 2.21s** and **63 PostgreSQL 16 tests passed in 17.70s**, using a separate disposable container/database on loopback port 25432. Ruff lint/format and mypy (31 source files) passed. The first regression fixture used intentionally similar names and therefore triggered the independent fuzzy rule; distinct fictional employers/roles fixed the fixture while retaining all assertions. The initial format check was corrected and rerun. Full remote quality results for this fix are reported with its PR/checks; private mailbox contents are never used in CI. A targeted pre-push scan of 152 working files and 231 historical blobs found no recognized credential/private-key patterns or missing relative documentation links. This report contains no real company list, addresses, message IDs, subjects, excerpts or credential values.

## Merge-readiness verification — 2 October 2026

Continued `feature/application-evidence-hub` from `3c4768c` without redesign, merging main, changing repository visibility or deploying cloud resources.

| Check actually executed | Result |
| --- | --- |
| Native Windows `python -m pytest -q` (isolated SQLite) | **73 passed, 3.73s** |
| Same suite with `TEST_DATABASE_URL` pointing to a separate PostgreSQL 16 container on 127.0.0.1:25432 | **73 passed, 20.06s** |
| Ruff lint and format, mypy | Passed; 31 application source files |
| Frontend Vitest | **19 passed** |
| ESLint, Prettier, strict TypeScript | Passed |
| Local Next.js production build and actual Docker image builds | Passed |
| Production Docker Compose, isolated project on ports 3001/8001 | All three services healthy; API/frontend/proxy/SQL connectivity passed |
| `scripts/verify_compose.py`, disposable project | Seed + duplicate-seed protection, migration check, restart, force-recreate and compose down/up passed without deleting volumes; jobs, application history, external evidence and drafts persisted |
| Chromium against the isolated production stack | **15 passed**; fictional fixtures only in committed tests |
| Linux container lock subprocess suite | **5 passed, 0.90s**; no production credential volume mounted |
| SQLite additive-migration regression with fictional legacy approved evidence | Upgrade/current/check, two downgrade/re-upgrade cycles, unchanged old columns/IDs/dates, NULL legacy actor and database actor constraint all passed |
| Disposable PostgreSQL migration CLI | Upgrade/head/current/check, downgrade to `5b2b812423a4`, re-upgrade/check passed; no schema drift |
| Personal app additive upgrade and recreation | Head `a812c4e7b901`; check reported no drift; no downgrade or fixture tests on personal data |
| Terraform fmt/init (`-backend=false`)/validate | Passed; no apply, deployment or paid resources |
| Real Gmail read-only request after backend recreation | Google profile identity matched the encrypted local account; an actual expired-access-token refresh succeeded; credentials preserved; no email mutation |

Provenance changes add only nullable bounded actor/note fields and a CHECK constraint. New approvals append actor-specific immutable metadata; legacy API/UI show unknown actor. No historical ApplicationEvent was rewritten. Lock tests verify active-owner 409 even with malformed metadata, crash recovery, diagnostic metadata, cleanup and backend-process restart on Windows and Linux. Lock paths intentionally remain empty after release; ownership belongs to the OS.

Before/after sorted-row SHA-256 fingerprints (excluding the two newly added nullable columns) matched for **26 external events, 107 immutable application-history events, 54 applications, 54 jobs and 62 source-evidence records**. All original fields, timestamps, message/thread IDs, sources and prior history remained unchanged. The real Gmail subset remains **21: 7 approved, 14 needs_match, 0 pending, 0 needs_review, 0 dismissed**. Structured actor on old approvals remains NULL/legacy_unknown rather than a fabricated human identity.

Authenticated SEEK and Indeed DOM was inspected through the visible browser. Private local DOM replay through the actual repository adapters produced four SEEK and two Indeed proposals in a disposable database; all six rendered in Activity Inbox, repeat import created zero, and canonical jobs/applications stayed unchanged. Three explicit application records suggested Applied, three viewed/visited activity records stayed Unknown. SEEK retained a full visible date only for explicit Applied-on-SEEK; Indeed's yearless dates stayed unknown. Raw personal cards, IDs, capture JSON and browser screenshots stayed outside Git. **Live extension-popup/install/download operation was not verified** because browser policy blocks extension-management URLs; no workaround attempted to access that page. The read-only DOM/replay alternative automated capture validation without requiring manual extension installation/JSON export. Backpacker public/Login pages were inspected; there was no authenticated session, so its adapter remains synthetic-fixture verified and account-history capability is unknown. See [platform-import.md](platform-import.md).

Complete PR inspection also found that a mailbox-only URL normalized to NULL could match a job whose source URL was NULL. Matching now requires a nonempty normalized URL; a fictional regression confirms that mailbox homepages cannot identify jobs. This does not recalculate or rewrite private evidence.

Initial observed-markup tests exposed adjacent inline date parsing and a fixture response missing UTF-8 charset. The adapter now reads the visible adjacent date element, and fixtures explicitly declare UTF-8; no assertion was weakened. Invalid-calendar and relative dates remain unknown instead of normalizing into invented dates. Windows tests exposed mandatory byte-range locking blocking diagnostic reads; ownership now uses a high-offset byte separate from JSON, and subprocess tests passed. An Alembic configuration deprecation was removed with `path_separator=os`.

Executed container commands used a dedicated project and environment file copied from `.env.example`, with Gmail disabled:

```sh
# repository root; use a disposable environment file with ports 3001/8001
export COMPOSE_PROJECT_NAME=whv-pr1-verify
export COMPOSE_ENV_FILES=/path/outside/repository/pr1-compose.env
docker compose up -d --build --wait --wait-timeout 180
docker compose ps
COMPOSE_SMOKE_DISPOSABLE=1 COMPOSE_SMOKE_API=http://localhost:8001 COMPOSE_SMOKE_WEB=http://localhost:3001 python scripts/verify_compose.py
# frontend/
E2E_BASE_URL=http://localhost:3001 npm run test:e2e
```

On PowerShell, set the same variables with `$env:NAME='value'`. Smoke internally executed `restart`, `up --force-recreate`, `down` and `up --wait`, keeping named volumes. The personal application was rebuilt/recreated separately with its original environment and volumes; data fingerprints above prove preservation. CI uses PostgreSQL 16 and additionally executes the additive migration downgrade/re-upgrade sequence. Remote run/check results are dated below and the latest-head result is available on [PR #1 checks](https://github.com/jimgod100/australia-whv-job-tracker/pull/1/checks).

A publication audit checked tracked/untracked source and full Git blob history for recognized provider credential/private-key patterns and 77 actual local credential/mailbox identifiers, without printing their values. No sensitive credential or private-mailbox marker was found; the initial extended scan matched the public Gmail OAuth scope, which was classified as public API configuration rather than a secret. Relative documentation links resolved, environment/credential/database/build files remained ignored, and existing screenshots showed fictional data. All generated E2E screenshots were restored to the curated repository versions. No known sensitive information was published. Pattern/known-value scanning is not a guarantee against every possible secret.

The authenticated GitHub branch page rendered the README, repository-relative documentation links and both curated screenshots correctly; the two screenshots and Quality badge all reported successful image loading. Private visibility, repository description and folder structure were visible. This rendered audit found a stale feature bullet claiming authenticated markup was unverified; it was corrected to distinguish actual SEEK/Indeed DOM replay from the unverified extension popup and Backpacker account history.

[Quality #12](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/36893275540) passed all four jobs on `c80f513`: real logs show **72 SQLite tests (6.10s)**, **72 PostgreSQL tests (22.45s)**, frontend tests/build/lint/types, additive migration downgrade/re-upgrade, Terraform, Docker seed/persistence and **15 Chromium tests**. The later mailbox-only URL regression raised the local backend total to **73** on both databases; final-head remote checks are linked on PR #1 rather than attributing an older run to a newer commit. No tests were disabled or assertions weakened. The repository remains private, PR #1 remains unmerged, and no unresolved review threads or submitted reviews were present when inspected.

## Automatic-sync foundation — 2 October 2026

Started `feature/automatic-application-sync` from merged main `b9045b8`. This is an incremental implementation checkpoint, not completion of scheduled real-account synchronization. The user selected a 180-day Gmail historical range.

- **104 SQLite tests passed (6.72s)** and **104 PostgreSQL 16 tests passed (36.64s)** against isolated databases, including deterministic automatic transitions, blocked regression/ambiguity/conflicting facts, cross-provider single-milestone linking, internal system provenance, scheduler leases/restart/backoff/auth-expiry, API range validation and migration preservation. Existing tests were retained.
- Frontend **20 tests passed**; lint and strict TypeScript passed. System approvals render as System automation rather than User or unknown legacy review.
- Ruff lint/format and mypy passed (36 application source files). The scheduler's SQLite lease test exposed Python-side naive/aware comparison; SQLAlchemy fetch-based update synchronization fixed it without weakening assertions.
- A fresh disposable PostgreSQL database passed upgrade/head/current/check → downgrade to `a812c4e7b901` → re-upgrade/check, with no schema drift. SQLite regression verifies that downgrade refuses existing system approvals instead of erasing their provenance.
- An ACL-protected external PostgreSQL custom-format backup was created and successfully restored into a separate PostgreSQL 16 database. Restored head/counts matched the unchanged personal source; see [historical-backfill.md](historical-backfill.md).
- The user-provided authenticated Backpacker Applications page showed 11 visible account-history records. Sent, Viewed and Deleted were distinct, with local dates/application/job IDs but no company or timezone. Real adapter import and persistent-session scheduling remain to be implemented/verified.

See [automatic-sync.md](automatic-sync.md) for the implemented foundation and remaining connector/runtime/UI/backfill gates. The personal database has not been migrated or backfilled for this new phase. The existing three-service personal Docker stack remains healthy and unchanged. New-worker Docker execution, real background operation and remote CI will be reported when executed; older runs do not prove this branch.

## Automatic worker integration — 3 October 2026 (Asia/Taipei)

The next increment implements four-service Compose scheduling, Gmail multi-strategy historical collection, persistent-browser history connectors, interactive local reauthentication and Sources / Sync. These are actual isolated-runtime results; personal-account backfill and this branch's remote CI remain separate pending gates.

| Check | Actual result |
| --- | --- |
| Latest backend suite, SQLite | **133 passed, 7.28s** |
| Same latest suite, PostgreSQL 16 on 127.0.0.1:25432 | **133 passed, 39.14s** |
| Ruff lint/format and mypy | Passed; 47 application source files |
| Frontend Vitest / lint / strict TypeScript / production build | **23 passed**; all checks passed |
| Fresh disposable four-service Compose project `whv-auto-verify` | Frontend, backend, PostgreSQL and sync-worker healthy; actual builds and startup executed |
| Fresh migration / `alembic current` / `alembic check` | Head **e32849a5d671**, no schema drift |
| `scripts/verify_compose.py` | Seed/idempotency, SQL/API/frontend proxy, worker heartbeat and provider initialization passed; data plus synthetic browser profile survived restart, force-recreation and compose down/up without volume deletion |
| Owned Linux headed Chromium / authentication-viewer fixture | Mandatory VNC password authentication confirmed; temporary control files cleaned; synthetic session cookie survived headless reopening; private profile permissions checked |
| Chromium against latest rebuilt disposable production Compose | **17 passed, 8.9s**; includes Sources / Sync and authentication UI fixtures |
| Terraform | fmt/check and validate passed using the installed provider; this attempt at online init timed out reaching registry.terraform.io; remote CI remains a separate gate |
| Publication/privacy audit before commit | 196 source files and 292 historical blobs scanned; no recognized credential pattern or any of 77 known private credential/mailbox markers found; relative documentation links resolved |

The latest suite additionally covers approved Gmail thread replies, exact UTC range filtering, malformed provider records, and delayed same-URL AJAX pagination. Synthetic provider responses do not log into real accounts. Generated browser screenshots were restored to curated fictional versions before publication. An initial Windows `localhost` database connection stalled; rerunning against explicit IPv4 127.0.0.1 passed, as reported above.

Reproduction uses `.env.example`, never the personal OAuth environment:

```sh
FRONTEND_PORT=3001 BACKEND_PORT=8001 SYNC_BROWSER_PORT=6081 docker compose --env-file .env.example -p whv-auto-verify up --build -d --wait --wait-timeout 180
docker compose --env-file .env.example -p whv-auto-verify ps
TEST_DATABASE_URL=postgresql+psycopg://test:test-only@127.0.0.1:25432/whv_test python -m pytest -q
E2E_BASE_URL=http://localhost:3001 npm run test:e2e
```

Run pytest in `backend/` with its development dependencies and Chromium installed; run npm in `frontend/`. PowerShell uses `$env:NAME='value'`. Persistence script requires `COMPOSE_PROJECT_NAME`, `COMPOSE_ENV_FILES`, `COMPOSE_SMOKE_DISPOSABLE=1`, `COMPOSE_SMOKE_API` and `COMPOSE_SMOKE_WEB` matching the disposable project. It includes a repository-owned fictional browser fixture, with no real provider credentials.

## Personal runtime and remote CI — 3 October 2026

This checkpoint supersedes earlier pending migration/import/CI statements without treating partial Gmail collection or a blocked platform session as complete.

- Refreshed ACL-protected external `pg_dump -Fc` backup: **74,040 bytes**, completed **02:58:32 Asia/Taipei**; a separate restore reproduced head `a812c4e7b901` and 54 jobs, 54 applications, 107 immutable history events, 26 external events and 62 source-evidence rows. The personal additive upgrade reached **e32849a5d671** with every original canonical/source row fingerprint unchanged.
- Real user-browser visible history produced **4 SEEK, 2 Indeed and 11 Backpacker observations** in the personal database. Only two explicit, company/title-complete Indeed observations created jobs; yearless dates prevented approval. A repeat through the original historical runs created **0 jobs / 0 external events / 0 canonical changes**; all five entity counts remained unchanged. Unknown eligibility and dates were verified in both new jobs. See [historical-backfill.md](historical-backfill.md).
- Actual worker recreation preserved the encrypted Gmail store and historical cursor. On reconnecting later, Docker Engine was stopped. Starting the installed Docker Desktop and executing `docker compose up -d --wait --wait-timeout 180` restored the original volumes. The first startup wait observed an unhealthy worker during temporary PostgreSQL DNS unavailability; its restart policy recovered and subsequent `docker compose ps` showed **all four services healthy**. No volume was deleted.
- Rebuilt latest backend and worker with `docker compose up --build -d --wait --wait-timeout 180 backend sync-worker`; both became healthy, database head stayed `e32849a5d671`, and the same 180-day Gmail run resumed with preserved counts/cursor. Actual reads revealed intermittent transport failures; GET requests now retry at most twice, while a failed OAuth POST transport is not replayed. Regression tests verify both paths. Automatic retry also clears stale failed-run completion timestamps.
- Latest local backend checks: **138 SQLite tests passed in 13.05s**, **138 PostgreSQL tests passed in 43.14s**. After the completion-timestamp fix, the affected scheduler suite passed again on both databases (11 PostgreSQL tests in 3.54s). Ruff lint/format and mypy passed; all old assertions remain enabled. The unchanged frontend's latest complete results remain **23 unit tests and 17 production Docker Chromium tests**.
- [Quality #18](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/37053136828) completed successfully on `eaaf274`. [Quality #19](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/37126618339) also completed with **all four jobs successful** on `9a4c103`: actual logs show **138 SQLite tests (11.97s)** and **138 PostgreSQL tests (47.33s)**, fresh/roundtrip migrations without drift, frontend tests/lint/types/build, fresh four-service Docker/persistence/browser checks and Terraform online init/validate. No test was disabled or assertion weakened.
- The owned Backpacker worker browser reached Cloudflare; one explicitly authorized checkbox click showed Verifying and then returned to the unchecked challenge. The connection was cancelled without bypassing access controls. SEEK's owned profile displayed **Sorry, you have been blocked**. Indeed's owned browser reached its normal sign-in page and then Google sign-in, which reported **Couldn't sign you in** and warned the browser may be unsupported/insecure. That failed attempt was cancelled and a fresh normal Indeed sign-in was prepared for the user to use its email option. These actual attempts do not establish authenticated background platform sync. Existing user-browser history import remains independently verified.
- Publication audit at this checkpoint inspected **196 working files / 363 historical Git blobs**, with zero recognized credential findings and no broken repository-relative Markdown links. A separate known-value scan checked **442 private credential/mailbox markers** without printing them; none appeared in the working files or historical blobs. `.env` remains ignored. New private DOM, backup and authentication screenshots remain outside the repository. Pattern/known-value scans cannot guarantee detection of all possible secrets.
- Read-only Gmail multi-strategy historical collection is running on the real account, preserving the requested start date and original frozen end. No full-range completion, post-backfill repeat scan or scheduled 20-minute successful run is claimed yet. The repository remains private and [PR #2](https://github.com/jimgod100/australia-whv-job-tracker/pull/2) remains draft and unmerged.

## Follow-up runtime verification — 3 October 2026

The existing user-browser sessions were refreshed through the visible application-history pages: SEEK returned four records within its displayed **last 90 days / maximum 100 applications**; Indeed returned two Applied records and explicit empty Archived and Interviews lists; Backpacker returned eleven records after the user completed its ordinary-browser sign-in. Replaying these fresh visible captures through the same adapters and historical runs produced **17 duplicate observations, zero new evidence/jobs and zero canonical changes**. No extension installation, manual JSON export, cookie copying or owned-worker authentication is claimed. Private capture files remain outside Git.

[Quality #20](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/37127003421) passed backend, frontend and infrastructure checks but failed one browser assertion when a newly created import batch was read before its recent-batch list arrived. The controlled select had no current-batch option during that window. The current batch is now always pinned in the select, and the browser test waits for the completed operation and asserts a valid ID before reload. A new delayed-response unit test failed against the old component and passed against the fix; no existing test or assertion was removed.

After the fix, **24 frontend unit tests**, lint and strict TypeScript passed. A fresh isolated `whv-sync-final-verify` four-service Compose stack built its production frontend, migrated an empty PostgreSQL database to `e32849a5d671` without drift, verified seed/duplicate-seed protection, SQL/API/frontend communication and worker health. The real persistence script passed restart, force-recreation and down/up without deleting named volumes, including its fictional headed-browser authentication/session fixture. **All 17 Chromium tests passed in 9.2s** against that production stack. These tests used only fictional data and never targeted the personal database. Generated screenshots were restored to the curated repository versions. Remote verification of the fix is recorded through [PR #2 checks](https://github.com/jimgod100/australia-whv-job-tracker/pull/2/checks) rather than attributing an older successful run to the changed code.

## Completed historical reconciliation and CI — 4 October 2026 (Asia/Taipei)

[Quality #21](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/37127927564) passed all four jobs on `1fd4027`. Actual logs confirm **138 SQLite tests (12.96s)**, **138 PostgreSQL tests (52.38s)**, **24 frontend tests**, lint/format/types/production build, fresh and downgrade/re-upgrade migrations without drift, Terraform init/validate, real Docker seed/persistence and **17 Chromium tests (16.0s)**. The batch-reload assertion that failed in #20 now passes. No assertions were removed or weakened.

The real 180-day Gmail run completed at **3 October 21:56:42 Asia/Taipei**, spanning 5 April through its original 2 October 19:00:05 UTC cutoff. It reports **286 unique evidence / 268 newly staged / 164 duplicate hits skipped / no limit reached**. Reconciliation reports **7 existing Job matches / 0 new Jobs / 0 automatic approvals / 0 new lifecycle links / 11 needs_review / 268 needs_match**. The four-provider aggregate is **303 evidence / 9 distinct matched Jobs / 7 existing Jobs / 2 Indeed Jobs created / 13 needs_review / 283 needs_match**. A keyword result is not assumed to be an application. See [historical-backfill.md](historical-backfill.md) for complete count semantics.

Post-backfill fingerprints proved all original **54 Jobs, 54 Applications, 107 immutable history rows and 62 source-evidence rows unchanged**. All **26 original external-evidence input records** matched the verified separate PostgreSQL backup restore. Repeating the completed Gmail run's reconciliation created zero Jobs, approvals or lifecycle links; all five entity counts stayed unchanged. A first local verification attempt encountered Windows cp950 decoding of private PostgreSQL JSON; explicit UTF-8 fixed the verification helper, and the real checks passed without printing private values.

On reconnecting at **4 October 02:32 Asia/Taipei**, Docker Engine was stopped again. The installed Docker Desktop was launched and `docker compose up -d --wait --wait-timeout 180` restored the original personal volumes and four healthy services. `/health` returned ok and the frontend proxy returned the historical aggregate. The overdue Gmail schedule automatically created a **scheduled** run at 02:33:10, without calling Sync now or modifying scheduling timestamps. A real `docker compose stop sync-worker` followed by `docker compose up -d --wait --wait-timeout 180 sync-worker` preserved that run's identity, original start, scope, budget and seen-message set; it remained running with twelve records already seen. This is verified automatic startup/recovery; completion is a separate gate. The configured interval remains 20 minutes, and the OAuth scope remains solely gmail.readonly. A local worker cannot execute while Docker Engine is stopped.

The same real scheduled run subsequently **completed at 02:49:40 Asia/Taipei**: **16 seen / 4 new / 32 duplicate hits skipped / 13 out-of-range messages skipped / no limit reached / no canonical changes**. It used 25 search strategies based on the post-backfill Job set, plus seven approved-thread reads. The source's last_success matched completion and next_run was exactly **03:09:40**, twenty minutes later. This verifies actual scheduled collection, overlap idempotency and restart recovery; it does not rely on a manual Sync now invocation or a fabricated clock.

After this run, all original canonical row fingerprints and the 26 original external-input records remained unchanged. A new external **135,464-byte** PostgreSQL custom-format backup was created inside a directory restricted to the current user, SYSTEM and Administrators; the copied file's three ACL identities were verified. A legacy PowerShell ACL-query helper initially returned no JSON; the existing backup was retained, checked with bundled PowerShell 7 and restored without overwriting it. Restore into a different empty PostgreSQL 16 database reproduced **e32849a5d671** and all eight table counts: **56 Jobs / 56 Applications / 109 ApplicationEvents / 315 external events / 64 SourceEvidence / 5 SyncRuns / 319 run-evidence associations / 4 source states**. The original pre-backfill backup remains available. No private dump or verification helper is tracked.

[Quality #22](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/37144813086) also passed all four jobs on `fb09410`; actual browser logs confirm **17 passed in 23.3s**, seed protection and full Docker persistence checks. The subsequent documentation pass corrected the original architecture diagram and Gmail descriptions to distinguish internal deterministic system decisions from manual proposal review. All application source remains the #21-tested implementation. Current-head verification is available through [PR #2 checks](https://github.com/jimgod100/australia-whv-job-tracker/pull/2/checks).

The extended publication audit on `fb09410` inspected **196 working files and 380 historical blobs**, with zero recognized credential findings or broken relative Markdown links. A separate scan checked **700 actual private credential/mailbox markers**, finding none in working files or Git history. GitHub metadata confirmed private visibility and the connector retrieved the committed README with relative screenshot/document links. The current in-app browser was logged out of GitHub and showed the expected private-repository 404, so this checkpoint does not claim a fresh authenticated browser rendering audit; the earlier dated rendered audit remains separate. Curated fictional screenshots were unchanged.

## Creation audit and Engine recovery — 4 October 2026 (Asia/Taipei)

Automatic job creation previously omitted the system actor/rule from its initial Not reviewed history, particularly for undated platform observations that could not proceed to Applied. New trusted creations now record versioned creation provenance in the same transaction. Manual/public job requests cannot forge that context. Existing immutable history is preserved, including the two older Indeed initial events that predate the correction.

A bounded literal Gmail confirmation rule derives company/title from one complete, unquoted confirmation sentence without replacing the original raw metadata or snippet. Its creation and Applied events retain separate rule identifiers and the derived identity. Missing dates cannot approve an application; receipt time is not filled in as a submission date. Quoted examples, forwarded subjects, truncation, repeated identities, conflicting explicit fields and ambiguous existing Jobs are covered by negative tests.

Actual local checks on the changed application code:

- `python -m pytest -q`: **159 SQLite tests passed in 8.64s**.
- `TEST_DATABASE_URL=<disposable PostgreSQL 16 database> python -m pytest -q`: **159 PostgreSQL tests passed in 46.54s**. No personal database was used by pytest.
- Ruff lint and formatting passed for **76 Python files**; mypy passed for **48 application source files**.
- Frontend: **24 unit tests**, ESLint, Prettier and strict TypeScript passed. A subsequent production `npm run build` completed successfully after the host session resumed.
- Isolated `whv-sync-final-verify`: real Compose build/up, all four health checks, migration head `e32849a5d671` without drift, duplicate-seed protection, restart, force-recreation and down/up with named volumes retained all passed. **17 Chromium tests passed in 8.9s** against its production frontend.
- The packaged Docker worker reconciled fictional dated Gmail and undated Indeed observations. The former produced distinct system-audited Not reviewed and Applied events; the latter produced only system-audited Not reviewed and kept its application date unknown. Repeats created no additional canonical events. The frontend API proxy returned the same audited histories. This is synthetic service-runtime verification, not a claim of a new real Gmail approval.
- A separate private backup restore replayed **272 verified Gmail observations**: zero new Jobs/approvals/links, all **109 existing history rows / 315 original external inputs preserved**, and zero new canonical changes on repeat. The identifiable real confirmation with a conflicting earlier observation correctly remained unverified. No existing research-export status or eligibility was promoted automatically.

At the later Windows session resume, Docker Engine was stopped and only workers had an automatic restart policy. Restoring the old configuration restarted a worker without its database. The Compose fix gives **all four services `restart: unless-stopped`**. Installed Docker Desktop was started; personal named volumes were preserved and the changed backend/worker source hashes matched the checkout exactly. Migration remained `e32849a5d671` with no drift.

A real `docker desktop restart --timeout 180` then verified **all four personal services recovered healthy without any Compose up/start command**, preserving their container IDs and the original scheduled Gmail run identity/start/frozen scope. The first verification helper mistakenly requested the proxy's intentionally unavailable `/api/health` and received 404; using the supported `/api/sync/sources` route and repeating the real Engine restart passed the complete check. Direct API health and frontend communication passed. This is actual Engine execution, not configuration parsing.

After recovery, row fingerprints proved **56 Jobs / 56 Applications / 109 immutable history rows / 64 SourceEvidence rows unchanged**. All **315 external input records** matched the independent PostgreSQL backup restore. The second scheduled Gmail run retained its original 4 October 03:09:41 start and committed progress; it was still running at this checkpoint. This run's completion is not claimed here. The earlier completed scheduled run remains separately verified above.

The publication check at this checkpoint inspected **198 working files / 385 historical blobs** with no recognized credentials or broken relative Markdown links; a separate check of **700 actual private credential/mailbox markers** found none. Real snippets, known-message comparisons, private restore data, fingerprints and verification helpers remain outside Git. Curated fictional screenshots were restored after E2E. The current-head remote verification is available through [PR #2 checks](https://github.com/jimgod100/australia-whv-job-tracker/pull/2/checks); previous #23 success on `923e20f` is not attributed to this new code.

Docker Desktop's Windows login AutoStart preference was observed disabled and was not changed. All container dependencies can now recover when the Engine starts, but a stopped Engine or powered-off computer cannot run local synchronization. See the official [Docker Desktop General startup setting](https://docs.docker.com/desktop/settings-and-maintenance/settings/).

## Legacy Gmail locator verification — 4 October 2026, 16:20 Asia/Taipei

The false original-observation conflict was reproduced with one actual read-only Google message GET, using the existing metadata-only field mask. Every original field matched except the numeric-account versus explicit-mailbox locator. The new comparison validates exact HTTPS Google host, supported path, exact message fragment and mailbox hash; altered content, dates, senders, metadata, wrong mailboxes and unsafe URLs still fail. Captured URLs and old run verification flags are never rewritten. A historical-worker regression also verifies that only the fresh run gains connector trust.

Actual checks on this correction:

- **181 SQLite tests passed in 8.44s**, and **181 tests against disposable PostgreSQL 16 passed in 52.13s**.
- Ruff lint and formatting passed for 77 files; mypy passed for 48 source files.
- A fresh real single-message observation on a separate private restore produced **one Job / one system Applied approval / two new history rows**, preserved all **315 original evidence inputs / 109 original history rows**, and repeated with zero additions. Missing application date and WHV/specified-work assessments remained unknown.
- The actual rebuilt Docker worker passed the same fresh real capture through `tick` and historical reconciliation on a second private restore, with a verified new run/evidence association and the same preservation checks. Both changed source hashes matched the running backend and worker images.
- Personal backend/worker rebuild and startup passed; all four services were healthy. Migration stayed **e32849a5d671**, `alembic check` found no drift, `/sync` returned HTTP 200 and the supported frontend Sources proxy returned the real worker heartbeat.
- Before rebuilding/requesting the historical recheck, a new **135,864-byte** ACL-protected PostgreSQL dump was restored independently. All eight counts and migration head matched: **56 Jobs / 56 Applications / 109 history / 315 external events / 64 SourceEvidence / 6 SyncRuns / 335 run associations / 4 source states**. Earlier backups were retained.

The second real scheduled run completed at **16:02:59**, preserving its original 03:09:41 start across Engine interruptions: **16 seen / zero new / 36 duplicate hits skipped / 13 out-of-range skipped / no limit reached / zero canonical changes**. The next check was saved for 16:22:59. A deliberate historical recheck from the original **5 April** start was then queued at 16:18:29 and started at 16:18:37; it uses fresh Google observations and a new actual cutoff. It was still collecting at this checkpoint. Personal automatic approval is not inferred from the separate-restore result.

[Quality #24](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/37187772689) passed on preceding commit `68be6df`: actual logs show **159 SQLite / 159 PostgreSQL / 24 frontend / 17 Chromium** tests, lint/format/types/build, migrations without drift, Terraform validation, seed protection and real Docker restart/recreate/down-up persistence. That run validates the Engine recovery changes, not this later locator fix. Current-head remote results are available through [PR #2 checks](https://github.com/jimgod100/australia-whv-job-tracker/pull/2/checks).

The pre-publication check inspected **199 working files / 399 historical blobs** and **700 actual private credential/mailbox markers**, finding no recognized credentials, actual private-marker matches or broken relative Markdown links. `.env` remained ignored. Both real-message captures, private dumps, separate restores and controlled verification helpers stayed outside Git. The production Sources / Sync page visibly showed the live worker, connected Gmail and the collecting historical recheck; the three job-board worker sources remained disabled/login-required, distinct from their previously captured ordinary-browser history.

## Provider milestone date correction — 4 October 2026

The completion audit found that an undated platform rejection carrying only an `application_date` could previously pass the occurrence-date gate and sort by that earlier application date. Three new regression cases failed against the old code: two inappropriate rejection approvals and one misleading historical ordering. The positive date-only Applied case already passed and remains supported.

A shared occurrence-date policy now validates transitions, canonical linking and historical ordering: message/event timestamps date the corresponding observation, while application dates support Applied only. Undated later statuses preserve their original fields and remain review proposals after dated history, without inventing chronology or rewriting canonical events.

Actual local results: **185 SQLite tests passed in 8.83s**, **185 disposable PostgreSQL 16 tests passed in 52.34s**, Ruff lint/format passed for 77 files and mypy passed for 48 source files. No assertions were weakened. [Quality #25](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/37188709445) previously passed the locator fix on `f8d76a0`: **181 SQLite (14.87s) / 181 PostgreSQL (57.71s) / 24 frontend / 17 Chromium (18.6s)**, plus all migration, Docker persistence, build and Terraform gates. That run is not attributed to this newer date-policy correction; latest-head checks remain linked on [PR #2](https://github.com/jimgod100/australia-whv-job-tracker/pull/2/checks).

Before the runtime upgrade, the worker was deliberately stopped to make a stable checkpoint. A new **139,099-byte** ACL-protected dump was restored into another independent PostgreSQL database. Migration and eight table counts matched: **56 Jobs / 56 Applications / 109 history / 316 external events / 64 SourceEvidence / 7 SyncRuns / 493 run associations / 4 source states**. Previous backups were retained. The active historical run and its private cursor were recorded for post-upgrade comparison rather than replaced by a new run.

After the actual backend/worker rebuild, all four services were healthy. The same historical run resumed with its original identity, start, scope, frozen cutoff and committed message set intact (**158 seen before / 165 after**). Both changed source hashes matched both real images. All **316 pre-upgrade original input records** matched the separate restore; fingerprints confirmed the original **56 Jobs / 56 Applications / 109 history rows / 64 source records** unchanged. `alembic check` found no drift and the production `/sync` page returned HTTP 200.

The pre-publication scan inspected **199 working files / 408 historical blobs / 702 current private credential/mailbox markers** with no findings or broken relative documentation links. Private backups, browser profiles and actual message captures remained outside Git. The real historical recheck was still collecting without an error at this checkpoint; no personal automatic approval is inferred from a running batch.

## Scoped history reader and personal approval audit — 5 October 2026

Real owned-profile diagnostics reproduced `Page.add_script_tag` failures under the providers' Content Security Policy. The reader now evaluates the same repository DOM adapters in a local scope, without script elements, global mutations, CSP bypass or Trusted Types changes. Nine strict-policy regression cases pass and explicitly prove that forbidden inline scripts remain blocked after capture. Existing page-owned globals remain unchanged. Three delayed-render cases failed before the shared readiness fix; authentication and collection now allow a bounded ten-second render window, immediately stopping on late redirects, passwords or active challenges. Delayed explicit empty histories and permanently unknown layouts have separate coverage.

Actual commands and local results:

- `python -m pytest -q`: **202 SQLite tests passed in 12.53s**.
- The same command with `TEST_DATABASE_URL` pointing to a disposable PostgreSQL 16 database: **202 tests passed in 52.76s**. No private database was used for pytest.
- `ruff check .`, `ruff format --check .`, `mypy app`: passed, **77 formatted files / 48 typed source files**.
- `docker compose up -d --build --wait --wait-timeout 180 backend sync-worker`: actual rebuild/startup passed. The active scheduled Gmail run retained its ID/start/frozen scope and previously seen set (**15 before / 15 after**); both changed files' hashes matched both running images.
- `docker compose ps`: **all four services healthy**; `docker compose exec -T backend alembic check`: **no new upgrade operations** at `e32849a5d671`.
- Actual packaged-worker reads using only its existing owned profiles: **SEEK login_required / Indeed login_required / Backpacker captcha**. Before the fix, late-render checks were incorrectly reported as markup/network failures. No source was falsely enabled, no credentials/session cookies were copied and no challenge was bypassed.
- The production Sources / Sync page loaded successfully after refreshing a transient rebuild-time fetch error; it visibly reported the completed Gmail history and live worker.

The fresh real Gmail historical recheck completed **4 October, 16:57:57 Asia/Taipei** with **291 unique evidence / 1 newly staged / 440 duplicate hits skipped / 0 out-of-range / no limit reached**. It created **one actual personal Job / one system Applied / two immutable history rows**. The audit verified both rules/version/actor and literal-identity provenance, an unknown application date and unverified visa assessments. All **316 original evidence inputs / 56 Jobs / 56 Applications / 109 history / 64 source rows** remained unchanged; older false connector-verification flags were preserved. Same-run reconciliation repeated with **zero new Jobs, approvals, links or entity rows**. The UI's latest four historical reports identify ten distinct Jobs; incomplete evidence is not treated as an application.

Before the reader upgrades, two stable ACL-protected backups (**141,115 bytes**, then **140,523 bytes**) were independently restored, matching migration and all eight counts. The latest checkpoint contains **57 Jobs / 57 Applications / 111 history / 317 external / 65 source / 11 runs / 683 associations / 4 source states**. Dumps, real captures, private hashes and helper scripts remain outside Git; earlier backups and named volumes were retained.

[Quality #26](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/37189529443) passed all four jobs on preceding `e15b53a`: actual logs report **185 SQLite (12.07s) / 185 PostgreSQL (73.36s) / 24 frontend / 17 Chromium (17.8s)**, migrations, lint/format/types/build, Terraform validation and real Compose seed/persistence checks. This validates the provider-date correction. Current reader-fix CI is reported through [PR #2 checks](https://github.com/jimgod100/australia-whv-job-tracker/pull/2/checks) and must be observed separately before attributing remote success to the newer code.

The pre-publication scan checked **199 working files / 418 historical blobs / 704 actual private credential and mailbox markers**, with no recognized secrets, actual private-marker matches or missing relative documentation links. `.env` remained ignored. No private captures, restored databases, backups or browser profiles were added to the checkout.

## Remote reader-fix completion and acceptance audit — 5 October 2026

[Quality #27](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/37219900612) completed successfully on `bbd3bd7`, with all four jobs green. Actual logs show **202 SQLite tests in 17.86s / 202 PostgreSQL tests in 59.95s / 24 frontend tests / 17 Chromium tests in 21.0s**. Lint, formatting, types, production build, fresh/roundtrip migrations without drift and Terraform checks passed. The production four-service Compose job passed seed idempotency, SQL/API/frontend connectivity and restart/recreation/down-up persistence before browser tests. Real account login was not used in CI.

At **01:26 Asia/Taipei**, the personal source-health API reported a live heartbeat and connected/enabled Gmail. Its latest real scheduled run completed at **01:18:30**, retaining its original **01:01:19** start across upgrades: **15 seen / one new observation / 28 duplicate hits skipped / 13 out-of-range / no ceiling / zero canonical changes**. Next run persisted at **01:38:30**. The other three sources remained disabled/login_required/requires_reauthentication; none had a successful scheduled platform run. Actual profile directories were mode **0700**, outside the source checkout, and the worker ran as UID **1000**.

The API historical aggregate matched the rendered result: **10 identified Jobs / 7 existing / 3 created / 4 needs_review / 296 needs_match**. Per-provider latest history: Gmail 291 observations and one automatic approval; SEEK four; Indeed two; Backpacker eleven. The source report separates finite browser-history imports from scheduled owned-profile health.

The [24-item acceptance audit](automatic-sync.md#acceptance-audit--5-october-2026) explicitly leaves the phase incomplete: real authenticated SEEK/Indeed schedules and broad normal-case unattended tracking are not proven. Current automated creation/approval provenance is verified, while two older immutable Indeed creation events remain legacy/unknown. No historical event was relabeled to hide this limitation. The repository and draft PR remain private/unmerged; no new product feature or paid deployment was added for this audit.

## Gmail reauthentication recovery — 26 October 2026

The Engine was stopped on re-entry. `docker desktop start --timeout 180` restored the existing four-service project; all services were healthy without recreating or deleting its named volumes. `alembic check` reported no new upgrade operations at `e32849a5d671`. Gmail's actual source state is now expired/session_expired/requires_reauthentication, with the last success still dated 4 October UTC. Therefore earlier successful scheduled reads are historical proof and are not described as current successful operation.

Fresh bounded reads using only the worker's owned profiles returned **SEEK login_required / Indeed login_required / Backpacker captcha**, zero visible records. No credential entry, CAPTCHA handling, cookie transfer or canonical import occurred. Private observations are outside Git. Windows Computer Use could not determine the browser URL confidently and stopped; no Google consent or platform sign-in was automated.

The recovery audit found two implementation defects: `/gmail/status` considered stored expired tokens connected, and successful OAuth did not clear the worker's reauthentication flag. Four regression cases failed before the correction. The callback now unlocks only an existing successfully reauthorized Gmail source, respects disabled sources and active leases, preserves last-success/counters and resumes the exact failed run/cursor through the scheduler. Wrong-mailbox or failed authorization cannot unlock it. No migration or additional permission scope is needed.

The first full-suite run also exposed a date-sensitive test: a fixed September fixture had aged out of the implicit recent-30-day window. The affected historical fixture tests now specify their fixed historical range and cutoff. Production date filters and all existing assertions remain intact.

Actual local checks after correction: **208 SQLite tests passed in 14.14s / 208 disposable PostgreSQL 16 tests passed in 75.16s**, Ruff lint/format passed for 77 files and mypy passed for 48 source files. Tests use fictional OAuth exchanges; they do not claim that the personal grant has been renewed.

Before the runtime update, a new **139,890-byte** ACL-protected custom-format PostgreSQL dump was restored into a separate empty database. All eight counts and the migration head matched: **57 Jobs / 57 Applications / 111 history / 317 external / 65 source / 12 runs / 683 run associations / 4 source states**. Previous backups and browser/credential volumes were retained. No personal fixture or simulated OAuth was run against the personal database.

`docker compose up -d --build --wait --wait-timeout 180 backend sync-worker` actually rebuilt and started the update; all four services were healthy. The changed API file's SHA-256 matched both running images. Direct and frontend-proxied `/gmail/status` both correctly reported disconnected while the actual source remained expired/requires_reauthentication. API health and the production `/sync` route returned successfully, and `alembic check` found no drift. Every full row in all five personal business tables matched the independent restore: **57 Jobs / 57 Applications / 111 history / 65 sources / 317 external events**, including original inputs and review metadata.

The publication scan checked **199 working files / 428 historical blobs / 704 actual private credential and mailbox markers**, finding no recognized credentials, actual private-marker matches or missing relative documentation links. `.env` remained ignored. The renewed personal grant and a resumed real Gmail run still require interactive authorization; local API verification does not establish that human step succeeded. Current-head remote verification is available through [PR #2 checks](https://github.com/jimgod100/australia-whv-job-tracker/pull/2/checks).

## Confirmed reauthorization and browser shutdown — 26–27 October 2026

The user completed Gmail's read-only reauthorization on 26 October. The actual source changed to connected/enabled with its reauthentication gate cleared. The **same** scheduled run that began at **14:16:39 UTC** resumed its saved scope and completed at **15:03:17 UTC**: **136 unique observations / 121 new evidence records / 117 duplicate hits / 13 out-of-range / no ceiling / zero Jobs created / zero automatic approvals / zero lifecycle links / 136 needs_match**. These are evidence counts, not 136 applications. The next scheduled time was persisted at **15:23:17 UTC**. The earlier disconnected checkpoint above describes the state before the user's authorization.

[Quality #29](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/40340964783) passed on `124124d`: all four jobs green, including **208 SQLite / 208 PostgreSQL / 24 frontend / 17 Chromium tests**, migrations, lint/types/build, Terraform validation and real Compose persistence. Its synthetic tests do not establish provider authentication.

A separate real SEEK authentication launch initially failed because Chromium retained three singleton-lock symlinks from a removed container. Before repair, the former hostname and PID were verified absent, no authentication/browser process or provider lease was active, and the local named volume had exactly one container owner. Only those orphan symlinks were archived into a mode-0700 directory in the same private volume; profile contents and cookies were retained. This was a verified one-time repair, not automatic lock deletion.

The worker now handles SIGTERM cooperatively, completes its current bounded tick and closes the separate authentication helper. The helper checks its own stop flag and closes Chromium normally. A 60-second helper cleanup allowance fits within Compose's 90-second stop grace period. A stable worker hostname reduces profile-host identity changes; the design still permits only one worker to own these profiles.

The new disposable shutdown fixture starts the actual worker entry point with a synthetic helper, launches real headed Chromium, sends SIGTERM, checks successful worker exit and browser closure, verifies the singleton lock is gone, then reopens the profile and verifies a fictional cookie survived. The old image failed this check. An abrupt exception-based shutdown also failed cleanup and was replaced with cooperative handling. The final image passed in an isolated container with **network disabled and no personal volumes**. This fixture is now part of the remote Compose verifier. It does not contact or authenticate a job board.

Actual local final-code checks: **210 SQLite tests in 13.96s / 210 disposable PostgreSQL 16 tests in 57.03s**, Ruff lint/format for 77 files and mypy for 48 source files passed. On 27 October the two affected test modules were rerun: **13 passed in 0.61s**, with the same lint/format/type checks green. Existing upstream deprecation warnings remain.

Before replacing the worker, a new **161,971-byte** ACL-protected PostgreSQL dump was restored into a separate database. Counts and migration head matched: **57 Jobs / 57 Applications / 111 history / 438 external / 65 source / 12 runs / 819 associations / 4 source states**, head `e32849a5d671`. `docker compose up -d --no-deps --wait --wait-timeout 180 sync-worker` ran after a safe stop at an idle provider boundary. File hashes in the live worker matched all three changed runtime modules, its hostname was `whv-sync-worker`, and the in-flight Gmail run identity, original scope and 136 seen observations survived unchanged.

The new real SEEK helper reached awaiting_user with a working temporary viewer. The user reported Google's unsafe-browser refusal and then supplied a screenshot of SEEK's application-history URL displaying Cloudflare **"Sorry, you have been blocked"**. This proves a provider refusal, not successful authentication. The helper expired at **15:18:11 UTC on 26 October**; its viewer URL is no longer returned. No security controls, credentials or sessions were changed to bypass the refusal. SEEK, Indeed and Backpacker scheduled sources remain disabled/requiring authentication.

On **27 October**, Docker Engine was again stopped. `docker desktop start --timeout 180` restored all four existing containers healthy with their original volumes; `alembic check` again reported no drift. Gmail remained connected and resumed the existing unfinished scheduled run originally started at **15:23:18 UTC on 26 October**, retaining its progress. That later run was still running at this checkpoint; completion is not inferred from its connected source state. The production frontend, API and database remain independent of the refused SEEK login.

Read-only comparison against the independent pre-OAuth restore confirmed all **57 Jobs / 57 Applications / 111 history / 65 source** rows were identical. All **317 original external evidence** rows retained every field except the monotonic revision counter: 15 counters increased on repeat processing; original inputs and review metadata were unchanged. The current external table has 438 rows. Both direct and frontend-proxied Gmail status agreed on a connected read-only grant. The completed run ID matched the pre-worker-update restore.

The publication scan checked **200 working files / 435 historical blobs / 991 actual private credential and mailbox markers**, with no recognized secrets, private-marker matches or broken relative documentation links. `.env` remained ignored. The user's blocked-page screenshot, profile-lock archive, captures and database backups remain outside Git.

The supplied refusal also exposed a diagnostic gap: explicit Cloudflare blocks were previously treated as unknown markup, which permitted backoff retries. The reader now classifies the visible block heading plus access-denied text as `provider_blocked`; the scheduler gates further automatic reads, and the existing authentication report displays its sanitized reason. Four additional regression cases cover direct and delayed block pages, stopped retry and quoted/hidden wording that must not trigger a block. Final local checks after this correction passed: **214 SQLite tests in 14.78s / 214 PostgreSQL tests in 73.08s**, Ruff lint/format for 77 files and mypy for 48 files using the backend's project configuration. No real provider was retried to test this change.

The later scheduled Gmail run subsequently completed at **14:11:57 UTC on 27 October** with its original 26 October start retained: **3 seen / 4 duplicate hits / 12 out-of-range / no ceiling / zero new evidence or canonical changes**. Before the provider-block runtime update, a fresh **160,188-byte** ACL-protected dump was restored independently: **57 Jobs / 57 Applications / 111 history / 438 external / 65 source / 13 runs / 822 associations / 4 states**, with migration head `e32849a5d671`. Earlier backups were retained.

The second pre-push scan included the shutdown commit: **200 files / 447 historical blobs / 991 actual private markers**, with no findings or missing relative documentation links. Current-head CI status is available through [PR #2 checks](https://github.com/jimgod100/australia-whv-job-tracker/pull/2/checks); an earlier green run is not used to claim that a later head passed.

Final code-head remote verification: [Quality #31](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/40519739217) passed all four jobs on `b725025`. Actual logs show **214 SQLite tests in 15.16s / 214 PostgreSQL tests in 51.49s / 24 frontend tests / 17 Chromium tests in 20.6s**, plus lint, format, types, production build, fresh/roundtrip migrations and Terraform validation. The Docker job explicitly passed active-helper SIGTERM shutdown with synthetic session retention, seed idempotency and restart/recreation/down-up named-volume persistence. The final committed-history scan covered **200 files / 454 blobs / 991 actual private markers**, with no findings or missing relative links.

`docker compose build backend sync-worker` completed locally, followed by a graceful worker stop and `docker compose up -d --no-deps --wait --wait-timeout 180 backend sync-worker`. All four personal containers were healthy. Both rebuilt images matched SHA-256 hashes for all six checked runtime modules, the worker retained its stable hostname, and `alembic check` found no drift. Direct health, frontend-proxied Gmail status and the production `/sync` route passed. The latest Gmail run and authentication state survived; board sources stayed disabled. Rechecking against the independent restore retained the same canonical and original-evidence comparisons reported above. A fresh isolated `docker run --rm -i --network none` check of the final worker image again passed headed-Chromium SIGTERM shutdown and fictional session persistence, without personal volumes. The verifier uses the supported `/api/gmail/status` proxy; `/api/health` is not an exposed frontend route.

## Existing-browser native bridge checkpoint — 27–28 October 2026

The existing optional extension now has **Send to local Tracker**, replacing JSON download/upload for supported account-history captures. A per-user native host accepts a single fixed extension origin and a bounded message, then sends the captured data through stdin to the fixed local backend command. Its Docker endpoint is pinned to a local named pipe or Unix socket; TCP, SSH and HTTPS endpoints are refused. No public endpoint, CORS relaxation, browser debugging port, password or cookie transfer was added.

The backend reuses `stage_event`, retaining the existing review boundary. A `browser_capture` run records the capture identity, hash, page URL and observed capture time; run/evidence links are explicitly unverified. Retries do not duplicate evidence or rewrite original content. A changed payload using the same capture ID is rejected. These captures cannot supply system approval or mark the separate owned-browser connector authenticated. No migration was required.

Actual local checks on 27 October: **242 SQLite tests passed in 13.66s / 242 PostgreSQL tests passed in 60.10s**. Ruff lint/format passed for 80 backend files and three bridge scripts; mypy passed for 49 application files. The five Node popup workflow cases passed, covering explicit send, optional permission refusal, retry identity, generic exclusion and an unavailable host. These use a simulated Chrome API and do not prove installation in the user's real browser.

`COMPOSE_SMOKE_DISPOSABLE=1 python scripts/verify_native_bridge.py` passed against a separate `whv-native-bridge-qa` Docker project on Windows. It used the actual generated `.cmd` launcher and native binary framing, called the real backend container and PostgreSQL, then checked first import, exact replay and a fresh capture ID for the same evidence. Exactly one evidence row was stored per unique fixture, with no canonical approval and all provider sources still disabled. Only fictional fixtures were used. The same transport check and popup tests were added to GitHub Actions.

Before the personal backend update, a fresh **161,089-byte** ACL-protected custom-format dump was restored into a separate database with matching counts: **57 Jobs / 57 Applications / 111 history / 441 external / 65 source / 15 runs / 832 run associations / 4 source states**, migration `e32849a5d671`. The worker was stopped cooperatively for the backup; `docker compose up -d --no-deps --build --wait --wait-timeout 180 backend` rebuilt the backend, then the existing worker was restarted. The isolated fixture was never run against this database.

On 28 October, `docker desktop start --timeout 180` restored the existing four personal services healthy. The deployed bridge module's SHA-256 matched the source and `alembic check` reported no drift. The isolated native transport check was repeated separately. Host files were prepared in an owner-protected folder outside Git, with a stable public extension identity and no signing private key stored. The Chrome native-host registry key was absent: preparation did not install an extension, register persistent access or grant optional permissions.

A read-only comparison against the independently restored pre-bridge backup found the original **57 Jobs / 57 Applications / 111 history / 65 source** rows identical. All **441 original evidence** rows retained their original content and review fields; five monotonic revision counters increased during Gmail replay. The current evidence table held 444 rows after background collection. The pre-push scan checked **208 files / 455 historical blobs / 1,003 actual private credential and mailbox markers**, with no recognized secrets, private-marker matches or missing relative links. Temporary captures, host configuration and backups remain outside Git.

Final transport inspection found an encoding boundary: JSON ASCII escaping expanded a roughly 451 KB Unicode transport fixture to 901 KB before forwarding, beyond the unchanged 700,000-byte input cap. The regression failed before correction. Forwarding now preserves UTF-8 directly, without increasing the cap. All 13 host/protocol tests passed afterward, with lint/format and mypy still green. The isolated Windows-launcher-to-PostgreSQL test also passed with a bilingual excerpt and verified the exact retrieved text. This change does not alter backend matching or approval rules. A subsequent scan including the initial bridge commit checked **208 files / 472 blobs / 1,005 private markers**, with no findings.

This checkpoint is a direct-send proof, not completed unattended application synchronization. It still needs real Chrome installation/permission/capture verification. Background page scheduling and automatic canonical reconciliation through the new collector remain future verification gates. The blocked Docker-owned platform sessions and original end-to-end acceptance limits remain in effect. See [setup, rollback and trust boundaries](browser-bridge.md).

## Literal board receipt reconciliation and bridge activation — 2 November 2026

The Gmail reconciliation change adds a bounded Backpacker receipt identity rule. Exact sender domain, whole subject with job ID, one complete anchored receipt template and matching existing Backpacker source ID plus normalized title are required. The employer and submission date are never inferred. System identity/approval rules are retained independently; receipts for the same dated milestone can link to existing history. A recognized non-employment immigration acknowledgment cannot propose Applied. Sixteen synthetic cases cover successful matching, raw-evidence preservation, replay, absent employer, provider mismatch, conflicting/multiple/partial receipts and cross-source lifecycle linking.

The 28 October read-only audit of retained Gmail found 13 complete literal board receipts; ten agreed with a retained platform job ID and normalized title. No canonical source existed for those board IDs, so this does not establish real automatic approvals. Eleven known historical public advertisement URLs were inspected in ordinary Chrome: seven named an employer and four were unavailable. No employer was guessed from related advertisements. A local enrichment-artifact write was rejected by automatic tool review (`blocked by policy`); it did not execute, was not retried through another tool, and no resulting personal Job/application enrichment was applied.

On 2 November, `docker desktop start --timeout 180` restored Docker Engine 29.8.0 and all four personal services healthy. Before any new real capture, an owner-protected **163,869-byte** `pg_dump -Fc` checkpoint was independently restored into a separate local PostgreSQL database. Counts/head matched: **57 Jobs, 57 Applications, 111 history, 65 sources, 445 external evidence, 26 sync runs, 905 run/evidence links, four source states**, migration **e32849a5d671**. The backup and restored personal records remain outside Git and separate from the disposable `whv_test` test database.

Following explicit owner authorization, `python scripts/prepare_browser_bridge.py --output <private-folder> --register` registered the single per-user native host. The registry path was read back and matched the prepared manifest. The owner reported loading the unpacked extension. Browser tooling refused access to Chrome's extension-management page; no alternate UI or policy workaround was attempted. Actual ordinary-Chrome SEEK history is readable and now displays nine records, bounded by the site's last-90-days/max-100 notice. Backpacker currently redirects to login. After the owner pressed Capture/Send on SEEK, a direct PostgreSQL audit verified a completed native `browser_capture` run: **nine seen, five new evidence records and four duplicates**. Canonical Jobs/Applications/history remained **57/57/111**. This proves real extension-to-host-to-container-to-PostgreSQL transport; unattended board scheduling remains unverified. A later Windows Computer Use inspection stopped because its current browser URL could not be established reliably; no alternate UI workaround was attempted.

Fresh local SQLite: **258 passed in 20.72s**. Ruff lint/format and mypy (49 source files) passed. The first PostgreSQL run started before its restarted disposable server finished recovery: **251 passed / seven setup errors**, all reporting `database system is starting up` or not yet accepting connections. This was a test-startup ordering error; no application assertion was weakened. A complete rerun started only after `pg_isready` returned accepting connections and finished **258 passed in 75.00s**. The five simulated-Chrome popup workflow tests also passed. The deployed database remained at migration head with no schema drift. Remote checks for the receipt change are separate from the earlier green Quality #34 head.

The pre-commit working-tree/history scan checked **209 files / 476 historical blobs / 1,007 actual private credential/mailbox markers** with no recognized secrets, private-marker matches or missing relative links. Real mail snippets, host configuration, backups and browser sessions remain outside Git. This checkpoint does not close the original unattended SEEK/Indeed acceptance gates.

The deployed receipt code was then verified in both rebuilt local images: all six module SHA-256 hashes matched the committed source. `docker compose build backend sync-worker`, graceful worker stop and `docker compose up -d --no-deps --wait --wait-timeout 180 backend sync-worker` completed successfully; all four services were healthy. Migration drift check, backend health, frontend-proxied Gmail status and the production Sync page passed. A separate network-disabled container, with no personal volumes, passed headed-Chromium helper shutdown and synthetic session persistence on the new worker image.

A read-only comparison with the independently restored 2 November backup found **57 Jobs / 57 Applications / 111 history / 65 source** rows identical, and all **445 original external evidence** content/review fields preserved. Five revision counters increased during replay; the current evidence count was 453. The one real SEEK native capture retained its nine/five/four seen/new/duplicate counts, and all bridge run/evidence links remained `connector_verified=false`. A read-only check using the deployed Gmail modules reproduced **13 complete board receipts, ten agreeing with retained platform identity, zero saved matching board sources and one recognized non-employment acknowledgment**, with zero database writes. No new real canonical approval is claimed.

Code-head remote [Quality #35](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/41326634937) completed successfully on `614403e`: all four jobs green. Actual logs show **258 SQLite tests (25.20s), 258 PostgreSQL tests (72.80s), 24 frontend tests, five popup tests and 17 Chromium E2E tests (18.0s)**. The real Compose job passed seed protection, native framed transport/deduplication, helper shutdown, and restart/recreate/down-up persistence. Lint, format, types, production build, migration roundtrip and Terraform validation also passed. Subsequent documentation-only head checks are available on [PR #2](https://github.com/jimgod100/australia-whv-job-tracker/pull/2/checks).

The post-code-commit privacy scan checked **209 files / 490 historical blobs / 1,013 actual private markers**, with no findings or missing relative links. Gmail was enabled/connected and resumed its original scheduled run after recreation; that run was still running at this checkpoint (11 observations, four new evidence, zero canonical changes), so a new completed scheduled read is not claimed. Three Docker-owned board sources remained disabled/login_required, distinct from the ordinary Chrome SEEK session proven above.

## Optional ordinary Chrome background collector — 4–5 November 2026

Version 1.2 implements a per-source optional Chrome collector, preserving the original worker for Gmail and unchanged owned-browser sources. New source fields select the collector and retain its last contact. Database leases and the existing due times govern collection; Chrome polls the local host every twenty minutes and after startup. A newly enabled source first receives a historical run. Bounded DOM collection feeds independent durable queues, numbered/hash-checked batches, shared reconciliation, safe transitions and system rule/version history. Original observation times survive delivery retries. The manual Capture/Send path still stages unverified evidence.

Actual final local checks: **284 Linux Docker SQLite tests passed in 34.13s / 284 isolated PostgreSQL 16 tests passed in 79.40s**, with all provider network traffic synthetic. This includes six real isolated Chromium extension cases exercising tabs/scripting, pagination, explicit empty history, login failure, unfamiliar markup and an SSO redirect that stops before reader injection. Twelve Node popup/background cases passed. Ruff lint/format (88 files), mypy (50 application files), frontend lint, formatting and strict types passed; **25 frontend tests** passed. The standalone frontend built in real Compose, and **18 Chromium E2E tests passed in 9.4s** against the separate QA stack. After reusing the responsive facts layout, the source-health E2E was rerun (**one passed in 867ms**) and the fictional-source screenshot was visually inspected. All four QA containers remained healthy and Alembic reported no schema drift.

Windows full Chromium initially failed to spawn (`spawn UNKNOWN`). Reinstalling the official bundled Chromium did not resolve that specific native-channel issue. Existing Windows headless-shell provider tests still passed; the new extension runtime suite was executed successfully in Linux Docker rather than skipped or weakened. The first Linux test-image layout also differed from the repository layout and failed one existing profile-boundary test; using the actual repository layout fixed it, with its assertion intact.

The first local QA E2E run had seven failures because the browser used `127.0.0.1:23000` while Compose configured `localhost:23000`. Mutation-origin protection correctly rejected those requests. Compose now accepts an explicit `PUBLIC_ORIGIN` override while retaining its localhost/port default. After configuring the exact QA origin, the full eighteen tests passed, including rejection of an unrelated origin. Existing demo screenshots regenerated by tests were restored; no private application screenshot was committed.

The real Windows generated launcher/native frame -> QA backend -> PostgreSQL check passed with fictional data. It verified manual staging/replays, a separate leased historical application with `review_actor=system`, its exact explicit application date and unverified legal eligibility, replay without another transition, and return to the owned collector. The fixture was soft-archived; evidence/history stayed retained. QA used a separate Compose project, ports, credentials and volumes. No registered personal host, real website permission, personal provider setting or personal application was changed to activate this collector during these checks.

Migration `f48c29a761b2` is additive. Source preservation, default collector, drift checks, guarded downgrade and roundtrip were tested. Sources / Sync shows collector choice/contact, stale-contact notice, normal history links and explicit fallback to the Docker browser. The implementation and activation/queue limits are documented in [browser-bridge.md](browser-bridge.md). Real background account activation, unattended authenticated runs and normal-case canonical updates through this new collector remain unverified until the owner grants the selected website permissions. Earlier real manual capture and Gmail results above remain separate evidence.

The pre-commit privacy pass checked **219 working files / 492 historical blobs / 1,013 actual private credential and mailbox markers**. It found no recognized credentials, private-marker matches or missing relative documentation links. `.env` remains ignored; no backup, profile, mailbox capture or credential file is tracked. The latest real Windows-launcher-to-QA-PostgreSQL verifier also passed after the final source inspection. Remote results for this implementation must be checked on its own commit; Quality #36 covers only the preceding baseline.

Code head `5b81209` passed [Quality #37](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/42048003500), all four jobs green. Remote logs show **284 SQLite tests (42.26s), 284 PostgreSQL 16 tests (83.60s), 25 frontend tests, twelve popup/background cases and 18 Chromium E2E tests (15.6s)**. Actual Compose checks passed synthetic browser-session retention, seed protection, native leased system approval/replay and restart/recreation/down-up named-volume persistence. Lint, formatting, types, production build, migration roundtrip and Terraform validation passed. The committed-history privacy scan expanded to **529 blobs**, still with no findings among 219 files and 1,013 private markers.

Before upgrading the personal database, the worker stopped cooperatively and a fresh **165,288-byte** ACL-protected PostgreSQL dump was independently restored. All eight counts and the previous head matched: **57 Jobs / 57 Applications / 111 history / 453 external evidence / 65 source evidence / 28 runs / 922 run associations / four source states**, head `e32849a5d671`. The backend/frontend were recreated and migration `f48c29a761b2` applied successfully. A read-only, whole-row comparison against that restore found **every original row in all eight tables identical**, after removing only the two new source fields; all four sources retained `owned_browser` and null Chrome contact. Backend source hashes, API health, frontend accessibility and Alembic's no-drift check passed. No persistent volume was removed.

After explicit owner authorization for the larger background scope, the existing per-user native host was updated in its original private directory. Registry readback identified the same manifest and installed/source Python text matched exactly after normalizing Windows line endings. Extension reload, per-site permission and real background enablement remain owner UI steps until observed. Gmail's real saved grant separately reported `expired/session_expired` after a failed check on 4 November; successful older runs are retained and are not presented as a currently connected account. Reauthorization was initiated in ordinary Chrome and left at Google's test-app warning for the owner.

The complete local `docker compose build backend sync-worker frontend` then finished, including the official Chromium download. Recreating only the worker with `docker compose up -d --no-deps --wait --wait-timeout 180 sync-worker` restored **all four personal services healthy**; its own healthcheck and four runtime source hashes passed. The new worker image separately passed `scripts/fixtures/worker_shutdown.py` in an explicitly disposable, **network-disabled container with no personal volumes**: SIGTERM closed the active synthetic browser and retained its fictional session. Engine **29.8.0**, Compose **v5.5.1**, existing database/credential/profile/control volumes retained. These runtime checks do not imply successful owner authentication for any blocked source.

## Current operational limitations

- Production Docker runtime and named-volume lifecycle checks passed both locally on Windows/WSL2 and on the GitHub Linux runner. No infrastructure verification blocker remains. No paid resources or Azure deployment were attempted.
- Extraction is deterministic and label-based; free prose is preserved for manual entry. URLs are not fetched. Vendor-specific exports require mappings. Imported classifications are claims, not legal assessments.
- JSON export preserves job/application/source content but does not restore database identities, merge relationships, company-only/document metadata or import drafts. Use PostgreSQL backups for full recovery.
- Matching is designed for personal datasets; batch review scans existing jobs per advertisement. Maximum 100 records per batch. Cross-batch approvals are not globally serialized; SQLite has weaker concurrency guarantees than PostgreSQL.
- Calendar flags use the API server date; expiry does not verify a live advertisement. Earlier real Gmail OAuth/sync/idempotency/refresh and seven delegated canonical approvals passed; the wider historical backfill and real scheduled Gmail completion/recovery have now passed. Authenticated job-board worker sessions remain unverified because of the actual provider refusals above. Gmail extraction requires literal metadata or a verified existing identity; most newly collected messages remain unmatched, so fully automatic tracking of every normal real application is not yet achieved. A keyword hit alone is not proof of a submitted application. The worker visits fixed application-history pages; there is no public-job crawler or legal-rules engine.
- Two upstream backend test deprecation warnings remain (Starlette/httpx transport and AnyIO alias). Playwright's NO_COLOR/FORCE_COLOR warning does not affect tests.
- Azure authentication, telemetry instrumentation and live monitoring remain future work. The original optional WebMCP tool is only verified through its mocked registry test.

## Reproduction

Use the README commands. `TEST_DATABASE_URL` must target an **empty disposable database**: fixtures create/drop application tables. Keep migration experiments separate from personal records. Browser checks need the running production frontend, FastAPI and seeded fictional data. Browser jobs are archived after successful checks; import review batches remain as audit data in the disposable database.

For the container-persistence check, start a disposable Compose stack with the default test configuration, set `COMPOSE_SMOKE_DISPOSABLE=1`, then run `python scripts/verify_compose.py` from the repository root. It defaults to ports 3000/8000 (override with `COMPOSE_SMOKE_API`/`COMPOSE_SMOKE_WEB`) and database/user `whv_tracker`/`whv`, creates fictional records, seeds examples, restarts/recreates services and performs down/up without deleting volumes. Never point it at a personal database.
