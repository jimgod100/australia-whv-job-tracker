# Australia WHV Job Tracker

[![Quality](https://github.com/jimgod100/australia-whv-job-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/jimgod100/australia-whv-job-tracker/actions/workflows/ci.yml)

A personal job-search workspace for a March 2027 arrival in South Australia, built as a full-stack and Azure engineering portfolio project.

## Problem

Working Holiday job searches span job boards, copied social posts and employer pages. Syndicated advertisements create duplicates; regional locations do not establish specified-work eligibility; application dates, evidence and follow-ups get lost. This project keeps those facts together without pretending that an algorithm can determine visa eligibility.

## Features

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

## Architecture

```mermaid
flowchart LR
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

Prerequisites: Docker Engine/Desktop with the `docker compose` plugin (v2 or later). The default ports are 3000 and 8000. PostgreSQL is private to the Compose network. Windows Docker Desktop requires a working WSL2 installation.

```sh
git clone https://github.com/jimgod100/australia-whv-job-tracker.git
cd australia-whv-job-tracker
cp .env.example .env
docker compose up --build
```

On Windows PowerShell, use `Copy-Item .env.example .env`. Open `http://localhost:3000`. The API container applies migrations before starting; health checks hold the frontend until the API is ready. Containers run as non-root except the official database image. Data lives in `postgres_data`.

Optional demo data:

```sh
docker compose exec backend python -m app.seed
```

The seed is idempotent and never runs automatically. Start with an empty database for actual applications. `docker compose down` preserves records; `docker compose down -v` permanently deletes the volume.

Without Docker (Python 3.12+, Node 22+):

```sh
cd backend
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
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

Backend tests default to isolated SQLite with foreign keys enabled. Set `TEST_DATABASE_URL` to an **empty disposable PostgreSQL database** for integration tests: tests create/drop all application tables. CI uses PostgreSQL. See [actual verification results](docs/validation.md) for checks executed in this environment.

Verified locally and in GitHub Actions: **40 backend tests on SQLite and 40 on PostgreSQL 16; 11 frontend tests; 7 Chromium workflows**. Production Docker Compose execution passed on both Windows/WSL2 and the GitHub Linux runner, including all three health checks, migrations, seed idempotency and retained data after restart/recreation/down-up. Lint, type checks, formatting, production build and Terraform validation passed. See the validation report for dated commands and results; Azure deployment has not been attempted.

## GitHub readiness

The [GitHub repository](https://github.com/jimgod100/australia-whv-job-tracker) is private during validation and retains the complete history, including `87ceacf` and `0c9979d`. Cloning requires authorized GitHub access. Local environment files, databases, dependency directories, build outputs and Terraform state are ignored. The example password is for disposable/local use only.

PRs and pushes to `main` run lint, type checks, tests, build and infrastructure validation. The backend job runs the same suite against **a real PostgreSQL 16 service**. The browser job builds all services and checks migrations, seed idempotency, frontend/API connectivity and named-volume persistence after restart, recreation and down/up. `scripts/verify_compose.py` requires `COMPOSE_SMOKE_DISPOSABLE=1` because it creates synthetic data and restarts the stack; it never deletes the volume. [Quality run #2](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/36084389962) passed all four jobs. The manual image workflow publishes to GHCR only when explicitly triggered; it does not deploy Azure.

## Deployment

Local operation needs no accounts. No cloud resources have been created. Azure is the target; the app has not been published to Sites because the requested Python/PostgreSQL deployment uses a separate Azure architecture.

The frontend server proxies API calls, keeping the backend URL and API token server-side. Hosted mode refuses to start with a short/missing API token. Before public ingress, configure an identity gate on the frontend. The MVP is single-user; a public frontend without authentication would expose its proxy and personal records.

See [Azure deployment guide](docs/deployment.md). Deployment workflows are manual and credential-dependent; a successful build is not evidence of deployment.

## Infrastructure

`infra/terraform/` defines a resource group, Container Apps environment, application containers, PostgreSQL Flexible Server, Key Vault and monitoring. Default cloud ingress is internal, requiring explicit access setup. Infrastructure validation does not create resources.

**Costs:** PostgreSQL Flexible Server has ongoing compute/storage charges even with no requests. Container Apps, log ingestion, Application Insights and Key Vault can also incur charges. No automatic apply or paid deployment is included. Obtain a region-specific estimate and review `terraform plan` before applying.

## Screenshots

Screenshots captured during local validation are stored in `docs/screenshots/`. They show fictional demo data, never private applications.

![Desktop dashboard](docs/screenshots/dashboard-desktop.png)

[Import review](docs/screenshots/import-review.png) · [Job list](docs/screenshots/jobs-desktop.png) · [Job detail and application](docs/screenshots/job-detail-desktop.png) · [Mobile dashboard](docs/screenshots/dashboard-mobile.png)

## Roadmap

1. Add and verify Azure identity access, managed secret delivery and a real deployment with a budget alert.
2. Add reviewed, idempotent email status proposals and approved employer-feed adapters.
3. Extend evidence review with attachment metadata and PostgreSQL trigram duplicate candidate retrieval.

## Assessment policy

Specified-work status is a user assessment, not a government determination. Confirmation requires recorded evidence, postcode, visa subclass and review date, but the app cannot verify whether that evidence is correct. Read the official [subclass 417 guidance](https://immi.homeaffairs.gov.au/what-we-do/whm-program/specified-work-conditions/specified-work-417) or [subclass 462 guidance](https://immi.homeaffairs.gov.au/what-we-do/whm-program/specified-work-conditions/specified-work-462) applicable to your visa. The app does not infer eligibility from regional status or calculate qualifying days. March suitability and priority remain transparent manual judgments.
