# Platform application-history synchronization

The background worker reuses the repository's DOM readers in dedicated persistent Chromium profiles. No extension installation or JSON handoff is needed for scheduled SEEK, Indeed or Backpacker history checks. Sources / Sync starts interactive authentication; the user logs in and the helper verifies the fixed account-history page before enabling reuse. Profiles stay in a private named volume outside source directories. No cookies are copied from the Codex browser, and no job-board credentials are stored in app configuration. Unknown layouts, active challenges and login redirects stop that provider with a visible sanitized error.

Each run captures batches of at most 100 records, with bounded scrolling and Next-page navigation. A requested record limit or navigation ceiling is reported as partial coverage. Only account-history pages are visited; this is not a public job crawler. Exact dates and company/title remain unknown when absent. Generic semantic pages remain explicit manual imports because no generic provider account URL is configured.

## Backpacker capability update — 2 October 2026

An authenticated account-history page at `/applications/` showed 11 rows, superseding the earlier unauthenticated checkpoint below. The adapter reads the application/job cells in `#manage-applications`, excluding cover-letter cells. Explicit application IDs, job IDs, full local date strings and literal Sent/Viewed/Deleted status are retained. Only Sent provides a date-only Applied suggestion; missing company and timezone are not inferred. Deleted is not an employer rejection, and Live/Paused job-ad status is not an application response. This real visible-DOM observation does not establish authentication of a separate worker profile; that requires the interactive flow and a successful worker run.

## Real persistent-profile attempts — 3 October 2026

The backed-up personal database now contains the 4 SEEK, 2 Indeed and 11 Backpacker visible-DOM observations. Repeating the same observations created zero new jobs, evidence or canonical changes. This imported history is separate from persistent-profile authentication and does not set a provider's last successful scheduled run.

| Owned worker profile | Actual browser result | Current verification boundary |
| --- | --- | --- |
| Backpacker | Cloudflare checkbox changed to Verifying after an explicitly authorized click, then returned to the unchecked challenge. Session was cancelled. | No authenticated owned profile or background history run; no bypass attempted. |
| SEEK | Provider displayed Sorry, you have been blocked. | Provider access controls prevented the owned profile from reaching history; no stealth or cookie transfer. |
| Indeed | Normal sign-in page opened; Google sign-in reported Couldn't sign you in and an unsupported/possibly insecure browser. | Failed Google attempt was cancelled; a fresh normal Indeed sign-in can use the provider's own email option if the user completes it. No credentials or MFA were automated. |

All three attempted owned profiles are distinct from the user's already authenticated browser. Account expiry and reauthentication are fixture/runtime verified, but successful ongoing scheduled platform operation remains unverified until an actual owned profile reaches readable history and a worker run succeeds.

At the owner's request, the failed viewer was closed and the existing ordinary browser was used instead. Authenticated Indeed Applied supplied two current observations; Archived explicitly showed Nothing yet and Interviews showed No interviews yet. Authenticated SEEK supplied four observations and explicitly limits its page to **last 90 days / maximum 100 applications**. Backpacker opened its normal Email/Password login without Cloudflare; after the owner completed sign-in, its current history supplied eleven observations. Fresh captures through the unchanged adapters/personal reconciliation pipeline identified **2 / 4 / 11 duplicates**, respectively, and created **zero evidence, jobs or canonical changes**. Backpacker capture excludes the cover-letter column. This approach needs no extension or manual JSON export, but is a controlled finite browser capture rather than an authenticated scheduled worker session. Original histories and source health remain unchanged.

## Optional manual extension

An optional [existing-browser native bridge](browser-bridge.md) now replaces the JSON handoff with **Send to local Tracker** for supported account-history pages. It uses the same capture and staging logic. Its first checkpoint remains explicit user capture/send; it does not establish an authenticated scheduled worker or automatically approve evidence. Preparation, per-user activation, permissions and verification boundaries are documented separately.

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

Site selectors are isolated in `extension/adapters/`. Fixture Chromium tests cover supported patterns, hidden-record exclusion, missing dates, IDs, repeat capture and unsupported sites. Authenticated SEEK, Indeed and Backpacker DOM was inspected on 2 October 2026; dated verification boundaries are recorded here and in validation.md. Current markup, experiments or virtualized records may differ; a zero-result capture reports failure unless the page explicitly states history is empty. Manual extension captures cover rendered records; the worker adds bounded scrolling and pagination.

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

## Follow-up verification — 3–4 October 2026

After the user signed into the ordinary Backpacker browser, its real application-history page exposed **11 records** with Sent, Viewed and Deleted states, application/job identifiers and full local dates. Company and timezone were absent. These records passed the existing adapter and historical import into the backed-up personal database. Missing company prevented automatic Job creation; Deleted was not classified as rejection. This later evidence establishes accessible account-level history and supersedes the earlier capability uncertainty, without claiming an authenticated worker session.

Fresh ordinary-browser captures of **SEEK 4 / Indeed 2 / Backpacker 11** replayed with 17 duplicates and no new canonical changes. No extension installation, manual JSON export, cookie copying or hidden session extraction was needed for this controlled finite import. The optional extension workflow above remains available; unattended checks use the dedicated worker described in [automatic-sync.md](automatic-sync.md), whose real owned job-board authentication is still a separate incomplete gate.

For automated chronology, a displayed application date can date Applied only. A later unsuccessful status without its own event date stays a review proposal; the application date never becomes a rejection date or rejection-ordering timestamp. Existing immutable captures and canonical history are preserved.


## Optional ordinary Chrome collector

Version 1.2 adds a separately selected ordinary-Chrome collector using per-source optional website permission, a durable per-provider queue and the existing database scheduler/reconciliation. The Docker worker continues to own Gmail and unchanged browser sources. Manual captures cannot claim system approval; leased native batches use the shared policy and preserve original capture/occurrence times. See [trust boundary, limits, setup and actual verification gates](browser-bridge.md#optional-background-collector). Real background activation is separate from synthetic test results and the earlier manual transport proof.
