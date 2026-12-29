# Ordinary Chrome history synchronization

The optional extension can send a captured SEEK, Indeed or Backpacker application-history batch directly to the local Tracker. This removes the JSON download/upload handoff. It uses the user's ordinary browser session; it does not transfer that session into Docker. Version 1.2 also implements optional background collection through the same local bridge. It is disabled until a source is enabled explicitly and its website permission is granted. The dated real-account proof below covers the earlier manual path; background activation and real scheduled account access remain separate verification gates.

## Flow and trust boundary

```mermaid
flowchart LR
  C[Ordinary Chrome: user-owned login] --> E[Extension: Capture then Send]
  E --> N[Native Messaging host: fixed extension origin]
  N --> D[Fixed local Docker socket and backend command]
  D --> V[Bounded history-page and event validation]
  V --> S[Existing stage_event and matching]
  S --> Q[(Activity Inbox and transport audit)]
```

The host accepts the fixed `stage_capture`, `configure_browser`, `poll_browser`, `browser_batch` and `browser_failure` operations, at most 700,000 UTF-8 bytes, and the single installed extension origin. It uses a fixed Docker executable, local named-pipe/Unix-socket endpoint, repository and backend module. Captured text is stdin data, never a command argument or shell program. TCP/SSH/HTTPS Docker endpoints are rejected. There is no new HTTP listener, CORS exception, browser debugging port or credential file. Docker and Python must be available on the local Windows host; Python's standard library is sufficient for the bridge itself.

The manual backend accepts version 1, one of three exact HTTPS account-history URLs, a timezone-aware capture time and at most 100 consistent platform events. An empty batch requires an explicit empty-history observation. It rejects mixed providers, duplicate identities inside a batch, arbitrary metadata and attempts to supply review actors. It stages evidence through the existing service and records a completed `browser_capture` run with its capture ID, content hash, history URL and observation timestamp. The run/evidence links have `connector_verified=false`. It does not mark the separate Playwright provider authenticated or change its schedule. Existing canonical jobs, applications and history are not changed by this transport.

Resending an identical capture ID is idempotent. Reusing that ID with different content is rejected. A new capture ID containing already-seen event IDs still preserves the first evidence and produces zero new evidence. PostgreSQL serializes these writes with the existing reconciliation advisory lock. SQLite remains a development/test fallback with weaker concurrency behavior.

The manifest includes a stable **public** extension identity key so the native-host allowlist does not depend on a checkout path. No signing private key is stored. `nativeMessaging` is optional and requested only when the user presses Send; ordinary Capture and JSON export retain their existing permissions.

## Optional background collector

```mermaid
flowchart LR
  A[Chrome alarm / startup] --> L[Native host: claim due source lease]
  L --> B[New inactive history tab in existing Chrome profile]
  B --> P[Bounded DOM parsing / pagination / scrolling]
  P --> Q[Per-provider durable local queue]
  Q --> N[Native host: leased numbered batch]
  N --> R[Shared verified-page reconciliation]
  R --> I[Ambiguous evidence: Activity Inbox]
  R --> H[Safe exact evidence: system history]
```

`SyncSourceState.collector` selects `owned_browser` or `ordinary_chrome`. The original worker claims only its own sources; Gmail continues using its supported read-only API. The Chrome collector polls the local bridge every twenty minutes and on browser startup, while the database controls actual provider due times: SEEK/Indeed three hours and Backpacker six hours by default. One due source is collected per wakeup. Keep ordinary Chrome and Docker running. Browser sleep/shutdown can delay collection; this is not a Windows service or cloud collector. Sources / Sync shows the selected collector and last Chrome contact, with a stale-contact notice after an hour.

Enabling/reconnecting a board explicitly creates a historical run before later scheduled runs. The reader creates its own inactive tab, visits only the fixed account-history path, selects Indeed's Applied tab where present, then reads rendered records using the existing adapters. It allows at most twenty pages, twenty scrolls per page and 500 records per collection. Limits are reported as partial coverage. Unknown markup, visible login/password forms, CAPTCHA and explicit provider blocks stop collection with sanitized errors. Credentials, cookies and hidden account state are never read. Only tabs created by the current invocation are closed. Abrupt service-worker termination can leave its history tab open; it never closes unrelated user tabs during recovery.

The local queue is bounded to 2.5 MB per provider. Each batch contains at most 100 events and 700,000 UTF-8 bytes. PostgreSQL persists a ten-minute lease, monotonically ordered batch sequence, capture ID and content hash; a run permits at most twenty batches including retries. An identical lost reply is acknowledged without repeating reconciliation. Expired leases can be reacquired while retaining original capture/occurrence times. Queues are independent, so a blocked provider cannot prevent another provider's collection. Disabling stops local reads immediately; an unavailable Tracker's disable notification is retried later. Permission removal stops reads. A deliberate reconnect or disable clears that provider's pending local queue; already imported evidence and canonical history remain retained.

Historical chunks stage evidence first; the final chunk reconciles in occurrence order. Verified native batches reuse `process_page` and the existing historical/matching/safe-transition policy. Only this leased execution path marks its run/evidence association verified. Manual Capture/Send remains unverified staging. System updates retain existing automation rule/version provenance, and captured advertisement claims cannot establish legal eligibility. This trust boundary assumes a locally trusted installed extension and OS account; DOM evidence is not a cryptographic provider attestation.

The additive migration `f48c29a761b2` preserves existing sources with the original collector as default, and adds last Chrome contact. Downgrade refuses while an ordinary-Chrome source is selected; switch those sources back to the Docker browser first. Sources / Sync provides that explicit fallback. A provider cannot be switched while a live lease or owned authentication helper holds it. Old operational runs remain in the audit, and no application history is deleted.

## Background permissions and enablement

The extension declares `storage` and `alarms`, plus three optional HTTPS website origins: `au.seek.com`, `myjobs.indeed.com`, and `www.backpackerjobboard.com.au`. Pressing **Enable** requests only the selected origin and optional native messaging. Chrome's host permission applies to the whole selected origin; repository code restricts collection to the fixed account-history path. There is no all-sites, cookie, password or Gmail browser permission.

After backing up the database and updating the app/migration, update the existing registered native-host installation using its original output directory; the installer refuses to replace another registered path. Reload the unpacked extension in Chrome, review the new permissions, and enable one provider. If needed, authenticate on the provider's ordinary page yourself and then press **Reconnect** in the extension. Historical collection starts automatically; subsequent due checks do not require opening the site or pressing Capture. Sources / Sync displays failures and reauthentication requirements. No extension permission or real background-source enablement is claimed until those steps are observed.

## Windows preparation and activation

Build/start the current backend first using the normal Compose instructions. The bridge is local-only and refuses cloud deployment mode. From the repository root, with Python 3.12 or newer:

```powershell
python scripts/prepare_browser_bridge.py --output "$env:LOCALAPPDATA\WHVTracker\BrowserBridge"
```

This prepares an owner-protected folder outside Git containing the host, configuration and launcher. It does **not** register a host or install an extension. Review the prepared files before activation.

After authorizing activation:

```powershell
python scripts/prepare_browser_bridge.py --output "$env:LOCALAPPDATA\WHVTracker\BrowserBridge" --register
```

Registration changes only `HKCU\Software\Google\Chrome\NativeMessagingHosts\au.whv_tracker.evidence`; it needs no machine-wide policy or administrator installation. An existing registration pointing elsewhere is not overwritten. Load the repository's `extension/` directory as an unpacked extension in ordinary Chrome, or reload that existing unpacked installation. Review the extension and its permission prompt. It is not published in the Chrome Web Store.

Open an authenticated supported account-history page, press **Capture visible records**, then **Send to local Tracker**. Grant the optional native-messaging permission if desired. Counts appear in the popup; evidence appears in Activity Inbox for review. Generic captures retain the JSON workflow. No job-board password, cookie export, OTP, MFA or CAPTCHA handling is part of this installation.

To unregister the matching bridge while retaining files:

```powershell
python scripts/prepare_browser_bridge.py --output "$env:LOCALAPPDATA\WHVTracker\BrowserBridge" --unregister
```

Remove the extension through Chrome separately if it is no longer needed. The host does not install a Windows service, startup task or background browser process.

## Verification

`node --test scripts/tests/browser_bridge_popup.test.cjs` covers explicit send, optional-permission refusal, a missing host, replay identity and generic capture exclusion using a simulated Chrome API.

`node --test scripts/tests/browser_sync_background.test.cjs` adds seven durable-background scenarios: denied permissions, lost acknowledgments across a fresh service worker, lease recovery with unchanged observation time, blocked-source isolation, offline disable recovery, concurrent wakeups/foreign-message rejection and sanitized provider failure.

`backend/tests/test_browser_collector_runtime.py` launches a separate Chromium extension profile with all provider traffic intercepted as fictional fixtures. It exercises real `tabs`/`scripting` APIs, full-page pagination, explicit empty history, login refusal, unfamiliar markup, stopping at an SSO redirect before reader injection, and closing only collector-created tabs. No real provider account or user browser profile is used. PostgreSQL tests cover leases, historical staging, exact replay, system provenance, unsafe batches, expiry, disabling and migration preservation.

Backend tests cover fixed-page validation, provider consistency, frame bounds, partial reads, origin restrictions, local-only endpoints, command/data separation, sanitized errors, original evidence preservation and idempotency on SQLite and PostgreSQL.

Against an **explicitly disposable** Compose database, `COMPOSE_SMOKE_DISPOSABLE=1 python scripts/verify_native_bridge.py` tests real framed process transport into the container and PostgreSQL, three manual sends, deduplication and the manual review boundary. It separately enables a fictional leased source, creates one system-approved fictional application, replays the batch without another transition, soft-archives the fixture and restores the original collector. It uses the generated `.cmd` launcher on Windows and the Python host on Linux. It never registers a host or installs an extension in a real user profile. The same check runs in GitHub Actions after Compose persistence tests.

On 2 November 2026, after explicit activation authorization and the owner loading the unpacked extension, a real SEEK Capture/Send reached the personal PostgreSQL database: nine seen, five new evidence records and four duplicates. A fresh private backup was independently restored first. Canonical Jobs/Applications/history remained unchanged at 57/57/111. This verifies the real Chrome transport path; the installer and permission clicks were performed by the owner. It does not establish unattended job-board synchronization. Provider refusals remain authoritative.

## Next verification gate

The real direct-send checkpoint has passed for SEEK. The optional scheduling/queue implementation now needs explicit website permission activation and real-account verification. Test real history readability, retry deduplication, browser restart and account expiry before enabling high-confidence automatic reconciliation for that collector. Existing Docker-owned-profile authentication and its source-health limitations remain documented separately.

Official references: [Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging), [activeTab's user-action boundary](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab), [installation methods](https://developer.chrome.com/docs/extensions/how-to/distribute/install-extensions).
