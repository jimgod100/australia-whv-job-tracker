# Visible application-history capture

The unpacked Manifest V3 extension in `extension/` reads supported records from the page the user opened and authenticated themselves. It requests only `activeTab` and `scripting`. It never reads passwords, cookies, background tabs or hidden records; it makes no backend authenticated scrape or login attempt.

## Use

1. Open Chrome/Edge extension management, enable Developer mode and load the repository's `extension/` directory unpacked.
2. Open your application-history page yourself. Click the extension, then **Capture visible records**.
3. Review the extracted text and identifiers. **Download review JSON**; open the local Activity Inbox and upload/paste that JSON under **Import visible platform application history**.
4. Select the review/matching queue, confirm job identity and inspect current versus proposed status. Approve or dismiss the evidence.

The explicit file handoff avoids storing a tracker bearer token in the extension or weakening the same-origin API boundary. Captures are not persisted in extension storage. A downloaded JSON file is personal job-search data: store/delete it according to your needs. No cross-site automatic transmission or cloud-to-localhost callback is enabled.

## Adapters and limits

| Adapter | Identity and visible fields |
| --- | --- |
| SEEK | Exact SEEK hosts, known application-card selectors, `/job/{id}` links |
| Indeed | Exact supported Indeed hosts, application-card selectors, `jk` links |
| Backpacker Job Board | Exact hosts, application-history/card selectors, `/job/{id}` links |
| Generic | Explicit opt-in; only semantic `data-application-record` / `data-field` markup |

Site selectors are isolated in `extension/adapters/`. Fixture Chromium tests cover supported patterns, hidden-record exclusion, missing dates, IDs, repeat capture and unsupported sites. **Authenticated live SEEK/Indeed/Backpacker pages have not been verified.** Their current markup, experiments or virtualized records may differ; a zero-result capture reports failure, not fabricated records. Adapt selectors against an actual visible page or use a manual structured export when needed. Only currently rendered records are captured; scroll/load additional history yourself.

Missing company, dates, status and location stay null. ISO date-only application dates are preserved without inventing a time/zone. Relative text such as “yesterday” remains only in the excerpt. Unknown statuses remain uncertain. A platform's application date is never used as its rejection date. Visible Applied proposes Applied, Application unsuccessful/Rejected proposes Rejected, and Employer viewed records evidence while retaining canonical status.

SHA-256 fingerprints include provider/host, visible job identity, company/title, displayed application date and status. Repeat capture is idempotent. A changed visible status produces separate evidence. Without a stable site application ID, a changed title/date format may create an additional review proposal; it cannot silently overwrite canonical state. Maximum 100 visible records per capture, 100 per API import, and 700 KB per upload.
