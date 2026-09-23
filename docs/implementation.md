# Incremental implementation record

## Phase 1: persistence and API

- New repository; no pre-existing application to preserve.
- Next.js / FastAPI / PostgreSQL, with optional SQLite for local checks when Docker is unavailable.
- Jobs, companies, sources, evidence, applications, application events, duplicate candidates and document metadata.
- Database migrations, loopback-only Docker Compose, explicit seed command.
- Validation checkpoint: backend API tests, migration upgrade and schema-drift checks before expanding workflow.

## Phase 2: frontend workflow

- Dashboard first preview, followed by list, detail, manual import and status workflow.
- Reusable shell, fields, badges, application editor and charts.
- Validation checkpoint: TypeScript plus application workflow component tests.

## Phase 3: search and review

- Server-side filtering, pagination and sorting; evidence-based duplicate review and merge.
- Dashboard and analytics share one backend summary definition.
- Validation checkpoint: filters, fuzzy duplicates, merge preservation, metrics.

## Phase 4: delivery quality

- Opt-in fictional South Australia data, automated tests and screenshots.
- README with exact commands and explicit verification limitations.

## Phase 5: cloud readiness

- Terraform and CI, with no cloud creation or credentials requested.
- Hosted frontend must use an identity gate; server-to-server token remains private.
- Final validation results are recorded in docs/validation.md.

## Completed checkpoints

- Phase 1: initial explicit migration upgraded successfully; Alembic reported no schema drift. First 8 API tests passed after tuning fuzzy company matching.
- Phase 2: TypeScript and application editor tests passed. Manual entry, details, document metadata and status changes run through the real API.
- Phase 3: search/filter/sort, duplicate review, merge retention and dashboard analytics verified through API and browser tests.
- Phase 4: production standalone server exercised in Chromium; desktop/mobile screenshots inspected. Additional security tests validate token access, CORS, evidence and conflict handling.
- Phase 5: Compose configuration parsed with the official CLI. Terraform formatting, provider initialization and validation succeeded. PostgreSQL 16 integration and migration round-trip checks passed. No Docker engine or Azure deployment was executed.
