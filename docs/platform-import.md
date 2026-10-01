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

Site selectors are isolated in `extension/adapters/`. Fixture Chromium tests cover supported patterns, hidden-record exclusion, missing dates, IDs, repeat capture and unsupported sites. Authenticated SEEK and Indeed DOM was inspected on 2 October 2026; the exact verification boundary is recorded below. Backpacker authenticated history remains fixture-only. Their current markup, experiments or virtualized records may differ; a zero-result capture reports failure, not fabricated records. Adapt selectors against an actual visible page or use a manual structured export when needed. Only currently rendered records are captured; scroll/load additional history yourself.

Missing company, dates, status and location stay null. ISO date-only application dates are preserved without inventing a time/zone. Relative text such as “yesterday” remains only in the excerpt. Unknown statuses remain uncertain. A platform's application date is never used as its rejection date. Visible Applied proposes Applied, Application unsuccessful/Rejected proposes Rejected, and Employer viewed records evidence while retaining canonical status.

SHA-256 fingerprints include provider/host, visible job identity, company/title, displayed application date and status. Repeat capture is idempotent. A changed visible status produces separate evidence. Without a stable site application ID, a changed title/date format may create an additional review proposal; it cannot silently overwrite canonical state. Maximum 100 visible records per capture, 100 per API import, and 700 KB per upload.

## Verification boundary — 2 October 2026

| Platform | Real account result | Adapter/pipeline result | Unverified boundary |
| --- | --- | --- | --- |
| SEEK — **VERIFIED WITH REAL ACCOUNT: visible history/DOM** | Authenticated Activity → Applied page at `au.seek.com/my-activity/applied-jobs` contained four rendered records. Visible fields included title, advertiser, location, literal activity status and explicit day/month/year. | Visible card DOM copied locally through the authenticated browser and replayed through the unchanged capture entrypoint plus updated SEEK adapter. Four proposals imported into a separate local Compose database; repeat import created zero. The only explicit Applied-on-SEEK record retained its date-only application date. Viewed/visited activity dates were kept in excerpts, not assigned as application dates. | The unpacked extension popup/install/download UI was not executed. No job links or external IDs were rendered in these history cards, so both remain null. |
| Indeed — **VERIFIED WITH REAL ACCOUNT: visible history/DOM** | Authenticated `myjobs.indeed.com` Applied tab contained two rendered records with title/company/location, `jk` links and literal Applied badges. Visible dates had day/month without a year. | Local DOM replay through the Indeed adapter captured two proposals with URLs/IDs and unknown application dates. Both staged Applied suggestions without changing canonical state. Repeat import created zero. Expired-ad decoration and typical response-time text did not imply rejection or employer response. | Extension popup/install/download UI was not executed. Exact application dates cannot be verified from the displayed yearless dates. |
| Backpacker Job Board — **VERIFIED WITH SYNTHETIC FIXTURES ONLY: adapter** | Real public site and Login page were inspected. The browser had no authenticated account session: email/password fields were displayed. | No authenticated application-history records were available for capture. Existing synthetic Chromium coverage passed. | An account-level history capability for this account is unknown. We did not log in, handle passwords, bypass CAPTCHA or invent a history page. |
| Generic — **VERIFIED WITH SYNTHETIC FIXTURES ONLY** | No live account history tested. | Explicit opt-in/unsupported-site fixtures passed. | Provider-specific history is not guaranteed. |

The browser controller disallowed extension-management URLs. To avoid requiring extension installation and a manual JSON handoff during validation, read-only browser DOM copies were replayed locally in Chromium through the same repository adapter/capture code. This is **real-page DOM replay**, not a claim that the extension popup ran on the live tab. No backend scraper, hidden-state/vendor API request, cookies or passwords were used to extract the records; ordinary visible-page navigation used the existing authenticated browser. The six proposals rendered in the isolated Activity Inbox; matching ran normally and all remained unmatched proposals. No canonical application changed and no personal production-like database was used for these tests. Raw DOM/capture files stayed in untracked private local scratch; no real titles, companies, IDs or screenshots are committed.

SEEK uses bounded ancestry around one `h4 [role=button]`, the semantic More-options button and explicit activity text. The page exposes no stable application-card attribute; this structural fallback can change and is deliberately bounded to avoid treating the whole list as one record. Indeed uses `data-jobkey`, `data-tn-element=atw-JobInfo`, role=heading and descriptive `atw-*` field classes, not generated `css-*` classes. Fixtures reproduce observed semantics with fictional names and IDs. Date-only values must be real calendar dates; relative, incomplete/yearless and impossible dates remain unknown. All status text is retained literally; only explicit supported statuses create proposals.
