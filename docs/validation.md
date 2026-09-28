# Verification report

Original local application checks were completed on **24 September 2026**. Infrastructure verification continued from `0c9979d` on **25–28 September 2026**, preserving the architecture and full Git history. Results below distinguish native Windows, local Docker and actual GitHub-hosted Docker execution.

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

## Infrastructure and GitHub verification (25–28 September 2026)

[Private repository](https://github.com/jimgod100/australia-whv-job-tracker). The original four commits, including `87ceacf` and `0c9979d`, were pushed without squashing or rewriting history. Browser creation used the existing GitHub account; Git over HTTPS successfully pushed the repository. The connector returned 404 for the new private repository, so actual workflow status and logs were inspected through the authenticated GitHub browser.

### Actual remote runs

| Run | Commit | Result |
| --- | --- | --- |
| [Quality #1](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/36084225160) | `0c9979d` | All four jobs passed; initial production Docker runtime, recreation persistence and 7 Chromium tests |
| [Quality #2](https://github.com/jimgod100/australia-whv-job-tracker/actions/runs/36084389962) | `bc4f926` | All four jobs passed in 4m 30s; expanded restart/recreation/down-up persistence and seed idempotency |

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

The current shell did not inherit the new PATH, so verification used `$env:LOCALAPPDATA/Programs/DockerDesktop/resources/bin/docker.exe` directly. `docker --version` returned **29.8.0**; `docker compose version` returned **v5.5.1**. Docker Desktop was actually launched. `docker info` and `docker compose up --build --wait` failed; its diagnostic log reported **WSL is not installed**. No local containers started, so remote CI success must not be presented as local Windows runtime proof.

The official `Microsoft.WSL` 2.7.13 installation was attempted with winget. The first non-elevated attempt failed with **0x80073d28**, requiring administrator authorization. The 25 September elevated attempt was cancelled at UAC. On 28 September the elevated installer started successfully; at 18:29 Taipei time Windows reported an active download (182 MB of 519 MB), so installation was still pending at this checkpoint. No automatic reboot or paid cloud deployment was performed.

### Publication and security checks

Before pushing, all historical source blobs and tracked filenames were inspected for credential patterns, private keys, environment/database files and embedded credentials. Variable interpolation and explicit test/example passwords were reviewed separately. The 28 September recheck covered **133 history text blobs** with no recognized provider-token/private-key findings and no sensitive runtime filenames tracked. `.env`, frontend environment files and local databases were confirmed ignored. This is a targeted pattern/filename review, not a comprehensive security audit.

README and documentation links use repository-relative paths; all relative file targets checked exist. The dashboard screenshot and Mermaid architecture diagram were visually verified in the GitHub-rendered README. The repository description, folder structure and private visibility were verified on GitHub. The README now includes the actual clone URL and Quality badge. A fresh authenticated `git clone --no-checkout` from GitHub retrieved all five commits through `bc4f926`; `git merge-base --is-ancestor 0c9979d HEAD` passed. Git author metadata and fictional examples remain intentionally present.

The 25 September `npm audit --omit=dev` returned **0 runtime vulnerabilities**. The full audit reported two moderate development dependency entries (`vitest` and `@vitest/mocker`), with a suggested major-version upgrade; no automatic breaking dependency upgrade was made. CI also reports upstream Node-action/deprecation warnings. These warnings did not fail the recorded runs.

## Remaining limitations

- Production Docker runtime and named-volume lifecycle checks passed on the GitHub Linux runner. Local Windows Docker runtime still depends on completing WSL setup; see the installation record above. No paid resources or Azure deployment were attempted.
- Extraction is deterministic and label-based; free prose is preserved for manual entry. URLs are not fetched. Vendor-specific exports require mappings. Imported classifications are claims, not legal assessments.
- JSON export preserves job/application/source content but does not restore database identities, merge relationships, company-only/document metadata or import drafts. Use PostgreSQL backups for full recovery.
- Matching is designed for personal datasets; batch review scans existing jobs per advertisement. Maximum 100 records per batch. Cross-batch approvals are not globally serialized; SQLite has weaker concurrency guarantees than PostgreSQL.
- Calendar flags use the API server date; expiry does not verify a live advertisement. No actual email account, scraper, feed scheduler or legal-rules engine is integrated.
- Two upstream backend test deprecation warnings remain (Starlette/httpx transport and AnyIO alias). Playwright's NO_COLOR/FORCE_COLOR warning does not affect tests.
- Azure authentication, telemetry instrumentation and live monitoring remain future work. The original optional WebMCP tool is only verified through its mocked registry test.

## Reproduction

Use the README commands. `TEST_DATABASE_URL` must target an **empty disposable database**: fixtures create/drop application tables. Keep migration experiments separate from personal records. Browser checks need the running production frontend, FastAPI and seeded fictional data. Browser jobs are archived after successful checks; import review batches remain as audit data in the disposable database.

For the container-persistence check, start a disposable Compose stack with the default test configuration, set `COMPOSE_SMOKE_DISPOSABLE=1`, then run `python scripts/verify_compose.py` from the repository root. It uses ports 3000/8000 and database/user `whv_tracker`/`whv`, creates fictional records, seeds examples, restarts/recreates services and performs down/up without deleting volumes. Never point it at a personal database.
