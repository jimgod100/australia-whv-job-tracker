# Verification report

Verified locally on 23 September 2026. This report distinguishes executed checks from prepared CI and deployment configuration.

## Executed checks

| Check | Actual result |
| --- | --- |
| Backend pytest, isolated SQLite with FK enforcement | **13 passed** |
| Same backend suite against an isolated PostgreSQL 16.15 database | **13 passed** |
| Ruff lint | **Passed**, no findings |
| Ruff formatting | **Passed**, all 21 Python files formatted |
| mypy on `app` | **Passed**, 16 source files |
| Vitest / Testing Library | **7 passed**, two test files |
| Frontend ESLint | **Passed**, no errors/warnings |
| Strict TypeScript | **Passed** |
| Runtime dependency audit | **0 reported vulnerabilities** from `npm audit --omit=dev`; Python `pip check` passed |
| Prettier format check | **Passed** |
| Next.js production build | **Passed**, all requested routes built |
| Independent clean Git clone | **Passed**: `npm ci`, generated route types, lint, format check, 7 frontend tests and production build; 13 backend tests also passed with the verified Python environment |
| Production standalone Node server | **Started successfully**, served UI and API proxy |
| Chromium browser workflows against production frontend + FastAPI/SQLite | **4 passed** |
| Desktop 1440px and mobile 390px screenshot inspection | **Completed**; mobile document had no horizontal overflow |
| Alembic upgrade → downgrade → upgrade on disposable SQLite | **Passed** |
| Alembic upgrade → schema check → downgrade → upgrade on disposable PostgreSQL | **Passed**; no schema drift |
| PostgreSQL demo seed executed twice | **Passed**, idempotent seed |
| `docker compose config --quiet` and service list | **Passed**, official Compose v5.5.1 CLI; postgres/backend/frontend resolved |
| Terraform 1.14.0 `fmt -check` | **Passed** |
| Terraform `init -backend=false` | **Passed**, signed AzureRM 4.81.0 provider; lockfile included |
| Terraform `validate` | **Passed** |

## Test coverage

Backend tests exercise job create/read/update/archive/restore, filtering/search/pagination/sorting, application workflow and audit history, analytics and follow-up exclusions, evidence requirements, null/unknown distinctions, salary and URL validation, normalized company uniqueness, source-scoped IDs, canonical URLs, fuzzy matching and recruitment-date context, duplicate merge preservation, document metadata, API token enforcement, CORS and sanitized validation errors.

Frontend component tests exercise application status/document/follow-up submission, failed saves, explicit merge confirmation, conservative assessment defaults, assessment visual semantics and the optional agent read tool's validation/cleanup.

The four browser tests use the actual API and cover:

1. Manual creation → Applied → CV and follow-up → reload/persistence → history → search/filter → archive.
2. Dashboard, all navigation destinations, list/detail screenshots and responsive dashboard.
3. Reviewing and merging the selected duplicate while retaining both sources and the other application/history.
4. Rejecting a confirmed-eligible assessment without evidence and denying cross-origin mutation.

The duplicate browser test chooses the exact compared record, including when archived older advertisements are also flagged. This avoids assuming that the first fuzzy candidate is the intended match.

The clean-clone pass caught a generated-file formatting issue. `next-env.d.ts` is now ignored by Git/Prettier, and `npm run typecheck` generates Next.js route types before running TypeScript. Source delivery excludes dependencies, runtime databases, build output, test traces and local environment files.

## Not executed / remaining prerequisites

- **Docker image builds and `docker compose up` were not executed:** this host has no Docker Engine. Configuration parsing passed, and the standalone frontend and backend runtimes were exercised directly. The GitHub CI browser job is prepared to build/start the actual three containers, but has not run on GitHub.
- **Azure plan/apply, public ingress, authentication and live monitoring were not exercised.** No Azure resources were created. Terraform validity is not deployment evidence. The frontend remains internal in the cloud definition until an identity gate is configured.
- Application Insights is provisioned by Terraform, but distributed tracing instrumentation and alert verification are not implemented.
- The optional WebMCP tool passed a mocked registry test. A browser exposing a real supported `document.modelContext` was unavailable, so native WebMCP integration is not claimed as verified.
- The backend suite emits two upstream deprecation warnings from the Starlette/httpx test adapter and AnyIO alias. They do not fail the tests; migration to the replacement test transport should accompany a deliberate dependency update.
- This is a single-user MVP. March fit and eligibility are manual assessments with validation/evidence, not an automated legal-rules engine. There is no scraping, Gmail OAuth, automatic feed scheduling, visa-day calculator or document editor.
- Duplicate candidate retrieval and analytics favor simplicity at personal scale. There is no load-test claim; add indexed candidate retrieval/paginated analytics before large datasets.

## Reproduction

Use the commands in the README. For PostgreSQL tests, provide `TEST_DATABASE_URL` to an **empty disposable** database; fixtures create and drop application tables. Keep a different database for migration round-trip tests and personal data. For browser tests, start the app, seed the demo data and run `npm run test:e2e`. Browser test records are archived after each test.
