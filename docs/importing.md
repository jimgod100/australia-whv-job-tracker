# Importing and reviewing jobs

Open **Import & review**. Paste an advertisement, choose a file or save a job URL. Extraction creates a persistent review batch, not a job. Batches survive refreshes and server restarts; use **Resume a saved batch** and **Load older batches** to return later.

## Supported formats

- **ChatGPT Daily Search JSON:** versioned `whv-recommendations-v1` wrapper with a `jobs` array. Each job requires title/company/location, explicit `date_discovered` and `discovered_by: "chatgpt_daily_job_search"`. This is a draft import, never automatic interest/application or legal eligibility.
- **URL:** HTTP(S), no embedded credentials or whitespace. The system does not fetch the website. Supply the missing advertisement facts during review.
- **Text:** explicit `Field: value` lines. Unlabelled prose is preserved without guessing company, title or location. Separate multiple advertisements with `---` on its own line. Conflicting repeated labels are flagged; the first value remains visible until corrected.
- **CSV:** UTF-8, optional BOM, comma delimiter, quoted/multiline cells. Use Job field names as headers. Aliases include `job_title`/`position`, `employer`/`company_name`, `url`/`job_url`, `posted`, `start`, `closing`, `advertisement`/`job_description`. Duplicate headers (including aliases), malformed quoting and inconsistent column counts are rejected.
- **JSON:** an array of job objects, a single object, or an object containing a `jobs`, `items` or `records` array. Unknown fields are retained in the original record and flagged. Arbitrary vendor schemas need a mapping adapter; the importer does not guess their meaning.

Example:

```text
Title: Vintage Cellar Hand
Company: Fictional Example Winery
Location: Barossa Valley
State: SA
Postcode: 5352
URL: https://example.com/demo-vintage
Start date: 2027-03-01
Description: Fictional advertisement for demonstration only.
---
Title: Agricultural Packing Worker
Company: Fictional Example Packing
Location: Riverland
State: SA
```

Use ISO dates (`YYYY-MM-DD`). Yes/no values accept `true`/`false`, `yes`/`no`, or `1`/`0`. Omitted facts remain unknown. Limits: 100 advertisements per batch, 100,000 characters per advertisement, 700,000 characters per submitted content, and a 1 MB HTTP request ceiling. Split large exports into smaller batches. The file picker accepts files up to 700 KB; encoded requests can reach the HTTP ceiling earlier, particularly with non-ASCII text.

## Review decisions

1. Check the original, extracted fields, missing information and matching keys. Title, company, location and state are required. State is deliberately not inferred from this app's South Australia focus.
2. Save corrections. **Other extracted facts** exposes additional imported fields such as salary or WHV evidence for correction. Save errors do not discard the original.
3. Choose a priority. No score is generated.
4. Approve a record, skip it, or attach its advertisement to a detected existing job. A duplicate requires explicit acknowledgement before a separate job can be created. Matching reasons and the previous application's status/history indicators remain visible.
5. Use **Select ready advertisements → Import selected** for records with no blocking errors, warnings or duplicate matches. An approval request is atomic: one invalid record rolls back the entire request. Retrying completed items does not create jobs again. Stale edits receive a conflict response.

Attaching adds source evidence and an audit event; it never overwrites application status or the existing job's facts. Importing creates the job, initial application, evidence and review audit event. Other jobs and their application histories are never deleted.

## Evidence and application exports

Imported specified-work and March-fit classifications are treated as unverified source claims. They are kept in the original advertisement but are not adopted as assessments. WHV acceptance without supporting evidence becomes unknown. A user can record a supported assessment on the job detail page after import.

**Export jobs** downloads all jobs, including archived/merged originals, application history and sources. On JSON review, an explicit checkbox can restore exported application fields and source URLs. The complete original application history, event IDs and timestamps are preserved inside an `imported_application_snapshot` audit event, not replayed as new applications. Dates are not invented. An invalid status, date or source URL blocks restoration.

The JSON format is a portable job export, **not a complete database backup**: it does not restore original database IDs, merge relationships, document metadata, import drafts or company-only metadata. Use `pg_dump`/`pg_restore` for full backups. Original snapshots remain accessible even when application restoration is not selected. Foreign exporter fields such as uppercase legacy statuses are not automatically translated.

## ChatGPT recommendation contract

Choose **ChatGPT Daily Search JSON**, then paste or upload:

```json
{
  "schema_version": "whv-recommendations-v1",
  "jobs": [
    {
      "title": "Vintage Cellar Hand",
      "company": "Fictional Demo Winery",
      "location": "Tanunda",
      "state": "SA",
      "source": "company career page",
      "source_url": "https://example.test/careers/fixture",
      "date_discovered": "2026-09-30",
      "whv_accepted": null,
      "specified_work_status": "Unclear / requires verification",
      "specified_work_reason": "Duties and employer evidence require verification.",
      "march_2027_suitability": "Unknown",
      "march_2027_reason": "Start date is not advertised.",
      "discovered_by": "chatgpt_daily_job_search"
    }
  ]
}
```

The queue labels the source **ChatGPT Daily Search** and preserves the explicit discovery date. Original source/provenance, eligibility and March claims remain in the original JSON for inspection; unverified assessments are not adopted. Import creates Not reviewed, never Interested/Applied. The full schema is available in the backend `RecommendationBatch` model; it extends validated JobInput fields with explicit provenance/date requirements. A future authenticated feed interface exists, but no public ingestion/feed endpoint or cloud-to-localhost access is enabled.

Gmail and platform application records use the separate [Activity Inbox evidence workflow](application-evidence.md); they are not job recommendation imports.

## Daily attention filters

The Jobs filters include reviewed, previously applied, previously rejected, follow-ups due within seven days (including overdue), and potentially expired advertisements. Imported approvals record review activity without assuming interest or applying automatically.

An advertisement is **possibly expired** when its closing date has passed or it was posted over 90 days ago. This is an advisory signal, not a live availability check, and does not change application status. A matching role with a newer posting date and evidence of a previous rejection is flagged as a **possible new advertisement**; missing dates do not establish a new recruitment round. Calendar comparisons use the API server's current date.
