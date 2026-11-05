# Australia WHV Job Tracker

[![Quality](https://github.com/jimgod100/australia-whv-job-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/jimgod100/australia-whv-job-tracker/actions/workflows/ci.yml)

A personal job-search workspace for a March 2027 arrival in South Australia, built as a full-stack and Azure engineering portfolio project.

## Problem

Working Holiday job searches span job boards, copied social posts and employer pages. Syndicated advertisements create duplicates; regional locations do not establish specified-work eligibility; application dates, evidence and follow-ups get lost. This project keeps those facts together without pretending that an algorithm can determine visa eligibility.

## Features

- Activity Inbox for external application proposals, manual matching, explicit approval/dismissal and safe batch review.
- Optional existing-Chrome bridge for manual Capture/Send and per-source background history collection, with bounded native messages, durable queues and shared conservative reconciliation. See [permissions, setup and real-account verification limits](docs/browser-bridge.md). Background collection requires explicit website permission and source enablement; the proven real SEEK Capture/Send path remains separate from that activation.
- Opt-in Gmail read-only OAuth: encrypted credentials, bounded multi-strategy historical search, known-thread replies and restart-safe scheduled checks. No attachment bytes or raw MIME storage.
- Persistent Chromium application-history connectors for SEEK, Indeed and Backpacker, with a short-lived local browser for user sign-in, session expiry detection and provider backoff. The existing manual/generic capture extension remains available.
- Sources / Sync page with independent provider controls, worker heartbeat, authentication recovery, explicit 30/90/180/365-day/custom/full bounded Gmail scopes and reconciliation counts.
- Deterministic system approvals with rule/version provenance, safe state transitions, conservative Job creation and multiple evidence records linking to one canonical milestone. Ambiguity stays in Activity Inbox.
- Versioned ChatGPT Daily Search JSON ingestion through Import & review.
- Job evidence timeline linking approved external records to immutable canonical application events.
- Persistent import review queue for URLs, pasted/multiple advertisements, CSV and JSON job exports.
- Conservative extraction, editable drafts, missing/conflicting fact warnings and atomic batch approval.
- Duplicate-aware import or evidence attachment, with previous application/rejection context.
- Review/applied/rejected/follow-up/possible-expiry filters and optional application-history restoration.
- Search, filters, pagination, sorting, priorities and archive/restore.
- Explicit WHV, specified-work and March 2027 assessments, with reasons and sources.
- Application status, CV/cover-letter metadata, dates and append-only edit history.
- Potential duplicate review and merge, preserving source evidence and original applications.
- Dashboard, follow-ups, response-rate and category/location/source/eligibility analytics.
- Opt-in fictional South Australia examples. No demo employer claims represent real vacancies.

## Daily workflow

**Discover → Import & review → Prioritise → Apply → Track responses.** Paste advertisements or upload a CSV/JSON file; review facts and matching jobs before approval. URL inputs are saved without scraping. Use `---` between pasted advertisements and explicit labels such as `Title:`, `Company:`, `Location:` and `State:`.

[Import formats, examples and review guide](docs/importing.md). Job exports retain original information; they are not full database backups.

**External source ≠ canonical state.** Public/manual imports are proposals; verified worker evidence passes deterministic identity, intent, date and safe-transition checks before an automatic canonical update. Uncertain cases remain in Activity Inbox. Read [automatic sync](docs/automatic-sync.md), [historical backfill and backup](docs/historical-backfill.md), [application evidence](docs/application-evidence.md), [Gmail privacy](docs/gmail-integration.md) and [platform sessions](docs/platform-import.md). No job applications are submitted and no email is sent or changed. Keep this personal application on loopback until hosted user authentication is added.

## Architecture

```mermaid
flowchart LR
  Worker[Persistent sync-worker] --> Gmail[Gmail read-only API]
  Worker --> Platforms[Local Chromium history connectors]
  Gmail --> Queue[External evidence / import queue]
  Platforms --> Queue
  GPT[ChatGPT Daily Search] --> Queue
  Queue --> Match[Deterministic matching]
  Match --> Policy[Deterministic safe-transition policy]
  Policy -->|Verified and safe| State
  Policy -->|Ambiguous or conflicting| Review[Activity Inbox review]
  Review --> State[Job + Application]
  State --> Events[Immutable application events]
  Web[Next.js / React] --> Proxy[Same-origin API proxy]
  Proxy --> API[FastAPI]
  API --> Services[Domain services]
  Services --> Database[(PostgreSQL)]
  Migrations[Alembic] --> Database
```

See [architecture and trade-offs](docs/architecture.md). API documentation is available at `http://localhost:8000/docs` when running locally.

## Tech Stack

Next.js App Router, strict TypeScript, React, Tailwind CSS, FastAPI, Pydantic, SQLAlchemy, PostgreSQL 16, Alembic, Docker Compose, Terraform, GitHub Actions, pytest, Vitest, Testing Library and Playwright.

## Local Development

Prerequisites: Docker Engine/Desktop with the `docker compose` plugin (v2 or later). Default loopback ports are 3000 (web), 8000 (API) and 6080 (interactive browser, listening only during authentication). PostgreSQL is private to the Compose network. Windows Docker Desktop requires a working WSL2 installation.

```sh
git clone https://github.com/jimgod100/australia-whv-job-tracker.git
cd australia-whv-job-tracker
cp .env.example .env
docker compose up --build
```

On Windows PowerShell, use `Copy-Item .env.example .env`. Open `http://localhost:3000`. Compose starts PostgreSQL, FastAPI, the production Next.js frontend and sync-worker. The API applies migrations before the other services start. Containers run as non-root except the official database image. Data lives in `postgres_data`. All four services use `restart: unless-stopped` so an Engine restart restores the complete dependency chain. Docker Desktop itself must be running; on Windows, its optional General setting “Start Docker Desktop when you sign in to your computer” controls login startup.

All providers start disabled. Sources / Sync enables each one deliberately; database settings persist and environment flags initialize new providers only. Gmail credentials use `gmail_credentials`; private Chromium profiles use `browser_sessions`; temporary authentication controls use `sync_control`. Normal down/up preserves all named volumes. See [Gmail setup](docs/gmail-integration.md) and [interactive sign-in](docs/automatic-sync.md) before enabling providers.

Optional demo data:

```sh
docker compose exec backend python -m app.seed
```

The seed is idempotent and never runs automatically. Start with an empty database for actual applications. `docker compose down` preserves records and sessions; `docker compose down -v` permanently deletes the named database, credentials and browser-session volumes.

Without Docker (Python 3.12+, Node 22+):

```sh
cd backend
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
alembic upgrade head
python -m app.seed
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Without `DATABASE_URL`, the API uses a local ignored SQLite file for convenience. PostgreSQL is required for deployment. Use `postgresql+psycopg://user:password@host:5432/database` and percent-encode special characters in manually supplied connection-string credentials. For the local Compose `POSTGRES_PASSWORD` variable, use URL-safe letters, digits, hyphens or underscores because Compose interpolates it into the URI. Keep the example password local only; Terraform encodes the separate Azure password automatically.

For native background sync, set `SYNC_BROWSER_PATH` and `SYNC_CONTROL_PATH` to private directories **outside the checkout**, then run `python -m app.sync_worker` in another backend terminal. Windows opens a visible Chromium window for authentication; Linux Compose provides its isolated local viewer. Do not share a user's ordinary Chrome profile with the worker.

## Database

`backend/migrations/versions/` contains explicit Alembic migrations. Foreign keys connect jobs, companies, sources, evidence and applications. Indexes support company/title, dates, status, source URLs and source-scoped external IDs. Unique constraints cover normalized companies, source names, one application per job and duplicate pairs.

Source URLs are indexed but not unique: the application must retain duplicate imports for review. A merge archives the non-surviving job without deleting its evidence, application or history. `DELETE /jobs/{id}` is a soft archive; `PATCH` with `archived: false` restores it. The surviving application remains authoritative after merge.

```sh
cd backend
alembic upgrade head
alembic check
alembic revision --autogenerate -m "describe schema change"
```

Review generated migrations before committing. Do not run downgrade against valuable data without a backup.

## Testing

```sh
cd backend
python -m playwright install chromium
python -m pytest -q
ruff check .
ruff format --check .
mypy app
cd ../frontend
npm run lint
npm run format:check
npm run typecheck
npm test
npm run build
```

Browser tests require running frontend/API servers and a disposable database:

```sh
cd frontend
npx playwright install chromium
npm run test:e2e
```

Backend tests default to isolated SQLite with foreign keys enabled. Set `TEST_DATABASE_URL` to an **empty disposable PostgreSQL database** for integration tests: tests create/drop all application tables. After starting PostgreSQL, wait until `pg_isready` reports accepting connections before running tests; a running container may still be recovering. CI uses a health-checked PostgreSQL service. See [actual verification results](docs/validation.md) for checks executed in this environment.

The current worker branch has passed SQLite/PostgreSQL tests, frontend tests, a production build and 18 Chromium E2E tests against four real Docker services. Container checks also exercised an authenticated local viewer with fictional content and persistent synthetic Chromium sessions through restart/recreation/down-up. See [dated counts and remote CI status](docs/validation.md). These synthetic checks do not establish real job-board login. The personal Gmail backfill and subsequent real system approval are verified separately in the dated report. Azure deployment has not been attempted.

## GitHub readiness

The [GitHub repository](https://github.com/jimgod100/australia-whv-job-tracker) is private during validation and retains the complete history, including `87ceacf` and `0c9979d`. Cloning requires authorized GitHub access. Local environment files, databases, dependency directories, build outputs and Terraform state are ignored. The example password is for disposable/local use only.

PRs and pushes to `main` run lint, type checks, tests, build and infrastructure validation. The backend job runs the same suite against **a real PostgreSQL 16 service**. The browser job builds all four services and checks migrations, seed idempotency, frontend/API connectivity and named-volume persistence after restart, recreation and down/up. `scripts/verify_compose.py` requires `COMPOSE_SMOKE_DISPOSABLE=1` because it creates synthetic data and restarts the stack; it never deletes the volume. [Quality run #18](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/37053136828) passed all four jobs on `eaaf274`; current branch checks are linked on [PR #2](https://github.com/jimgod100/australia-whv-job-tracker/pull/2/checks). The manual image workflow publishes to GHCR only when explicitly triggered; it does not deploy Azure.

## Deployment

Local job tracking needs no external accounts. Optional Gmail uses a Google OAuth test project/client; no paid hosting resources or billing were enabled. Azure is the hosting target; the app has not been published to Sites because the requested Python/PostgreSQL deployment uses a separate Azure architecture.

The frontend server proxies API calls, keeping the backend URL and API token server-side. Hosted mode refuses to start with a short/missing API token. Before public ingress, configure an identity gate on the frontend. The MVP is single-user; a public frontend without authentication would expose its proxy and personal records.

See [Azure deployment guide](docs/deployment.md). Deployment workflows are manual and credential-dependent; a successful build is not evidence of deployment.

## Infrastructure

`infra/terraform/` defines a resource group, Container Apps environment, application containers, PostgreSQL Flexible Server, Key Vault and monitoring. Default cloud ingress is internal, requiring explicit access setup. Infrastructure validation does not create resources.

**Costs:** PostgreSQL Flexible Server has ongoing compute/storage charges even with no requests. Container Apps, log ingestion, Application Insights and Key Vault can also incur charges. No automatic apply or paid deployment is included. Obtain a region-specific estimate and review `terraform plan` before applying.

## Screenshots

Screenshots captured during local validation are stored in `docs/screenshots/`. They show fictional demo data, never private applications.

![Desktop dashboard](docs/screenshots/dashboard-desktop.png)

[Import review](docs/screenshots/import-review.png) · [Job list](docs/screenshots/jobs-desktop.png) · [Job detail and application](docs/screenshots/job-detail-desktop.png) · [Mobile dashboard](docs/screenshots/dashboard-mobile.png)

![External evidence review using a synthetic Gmail fixture](docs/screenshots/activity-evidence.png)

## Roadmap

1. Add and verify Azure identity access, managed secret delivery and a real deployment with a budget alert.
2. Review remaining ambiguous Gmail evidence and activate and verify the optional ordinary-Chrome background collector across real authenticated sources.
3. Add indexed matching candidate retrieval and a host-authenticated recommendation feed when actual usage requires them.

## Assessment policy

Specified-work status is a user assessment, not a government determination. Confirmation requires recorded evidence, postcode, visa subclass and review date, but the app cannot verify whether that evidence is correct. Read the official [subclass 417 guidance](https://immi.homeaffairs.gov.au/what-we-do/whm-program/specified-work-conditions/specified-work-417) or [subclass 462 guidance](https://immi.homeaffairs.gov.au/what-we-do/whm-program/specified-work-conditions/specified-work-462) applicable to your visa. The app does not infer eligibility from regional status or calculate qualifying days. March suitability and priority remain transparent manual judgments.

## Evidence integrity and verification safety

Approvals record a bounded direct-user or delegated-agent actor and authorization context in evidence and immutable application history. Earlier approvals remain **legacy/unknown**, without rewriting history. Gmail operation locks recover safely after process/container failure using OS ownership; malformed metadata cannot bypass a live lock. See [application evidence](docs/application-evidence.md) and [Gmail storage/lock details](docs/gmail-integration.md).

The automatic-sync branch has passed 284 backend tests on Linux Docker SQLite and disposable PostgreSQL 16, including real isolated Chromium extension APIs, plus twelve simulated-Chrome popup/background workflow tests. Local verification also passed 25 frontend tests and 18 Chromium checks against a separate production Compose stack. Migrations, lint, formatting, types, build and named-volume restart/recreate/down-up checks passed locally. Terraform online init/validate also passed in real GitHub Actions on the previous head. Actual remote checks for the latest head are linked on [PR #2](https://github.com/jimgod100/australia-whv-job-tracker/pull/2/checks); [validation.md](docs/validation.md) records dated results and real-account limits. The private personal database was backed up and restored separately before migration/backfill. These are verification results, not Azure deployment claims.

The first real 180-day Gmail backfill completed with 286 unique evidence records and 164 duplicate hits skipped, without reaching its configured limit. The later fresh recheck completed with 291 unique observations, 440 duplicate hits skipped and one actual system Applied approval. Combined latest historical reports identify ten matched application Jobs, including two Indeed Jobs created with unknown application dates and eligibility. This evidence collection is broader than confirmed applications: incomplete records remain in Activity Inbox. Existing authenticated user-browser history was read successfully for all three platforms; their separate worker profiles remain blocked at authentication. Do not interpret those finite captures as unattended platform synchronization. Docker Desktop must remain running for local scheduling.

The personal volume contains private Gmail evidence. Do not run destructive-table test fixtures or the Compose smoke helper against it. For an isolated Compose project, use `COMPOSE_PROJECT_NAME`, a separate `COMPOSE_ENV_FILES` file and different `FRONTEND_PORT`/`BACKEND_PORT` values. Set `PUBLIC_ORIGIN` to the exact browser origin for that frontend port; the proxy intentionally rejects other mutation origins. The smoke helper accepts `COMPOSE_SMOKE_API` and `COMPOSE_SMOKE_WEB` for those loopback endpoints; set `COMPOSE_SMOKE_DISPOSABLE=1` only after confirming the project uses disposable volumes. A full PostgreSQL backup is still required for recovery of personal history.

Gmail grants can expire or be revoked. Sources / Sync then requires interactive reconnect; stored encrypted tokens alone do not count as connected. Successful same-mailbox OAuth makes an already enabled schedule due again and resumes its existing run, preserving progress. Disabled schedules remain disabled. See [reconnection behavior](docs/gmail-integration.md#reconnecting-an-expired-grant) and the [26 October validation](docs/validation.md#gmail-reauthentication-recovery--26-october-2026).

The optional [ordinary Chrome collector](docs/browser-bridge.md) adds durable background queues and shares the existing scheduler and system approval rules. Website permissions are requested per source. Its implementation has synthetic coverage; real account activation and unattended operation must still be verified. Manual Capture/Send retains its review boundary.
