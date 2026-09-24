# Verification report

Verified locally on **24 September 2026**, continuing commit `87ceacf` without replacing the existing architecture. Results below distinguish executed checks from prepared CI.

## Executed checks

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

## Infrastructure and GitHub status

The PostgreSQL integration job in `.github/workflows/ci.yml` runs pytest with `TEST_DATABASE_URL` connected to a real PostgreSQL 16 service. The Compose/browser job builds the frontend/backend and starts all three services. It now runs `scripts/verify_compose.py`, checking health and migration drift, recreating containers without deleting the volume, then verifying job/application/history/import-draft persistence before browser tests.

**That Compose smoke script has not executed here**, because Docker Engine is absent. It was reviewed and linted; direct PostgreSQL restart persistence was verified separately and is not a substitute for container-volume verification. The original PostgreSQL health check, named volume, startup migrations and dependent-service health checks remain intact.

The local Git history is retained. No GitHub remote or repository was created, nothing was pushed, and GitHub Actions has not run remotely. The credential check was a targeted pattern/filename inspection, not a comprehensive security audit. Git author metadata and fictional UI examples remain intentionally present. Dependency audits are point-in-time results, not a security guarantee.

## Remaining limitations

- No Docker build/start/runtime or actual named-volume recreation result can be claimed until an Engine-backed run passes. No paid resources or Azure deployment were attempted.
- Extraction is deterministic and label-based; free prose is preserved for manual entry. URLs are not fetched. Vendor-specific exports require mappings. Imported classifications are claims, not legal assessments.
- JSON export preserves job/application/source content but does not restore database identities, merge relationships, company-only/document metadata or import drafts. Use PostgreSQL backups for full recovery.
- Matching is designed for personal datasets; batch review scans existing jobs per advertisement. Maximum 100 records per batch. Cross-batch approvals are not globally serialized; SQLite has weaker concurrency guarantees than PostgreSQL.
- Calendar flags use the API server date; expiry does not verify a live advertisement. No actual email account, scraper, feed scheduler or legal-rules engine is integrated.
- Two upstream backend test deprecation warnings remain (Starlette/httpx transport and AnyIO alias). Playwright's NO_COLOR/FORCE_COLOR warning does not affect tests.
- Azure authentication, telemetry instrumentation and live monitoring remain future work. The original optional WebMCP tool is only verified through its mocked registry test.

## Reproduction

Use the README commands. `TEST_DATABASE_URL` must target an **empty disposable database**: fixtures create/drop application tables. Keep migration experiments separate from personal records. Browser checks need the running production frontend, FastAPI and seeded fictional data. Browser jobs are archived after successful checks; import review batches remain as audit data in the disposable database.

For the container-persistence check, start a disposable Compose stack, set `COMPOSE_SMOKE_DISPOSABLE=1`, then run `python scripts/verify_compose.py` from the repository root. It uses default ports 3000/8000, creates fictional records and recreates all containers. Never point it at a personal database.
