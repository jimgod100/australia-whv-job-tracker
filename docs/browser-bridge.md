# Existing-browser bridge: first transport checkpoint

The optional extension can send a captured SEEK, Indeed or Backpacker application-history batch directly to the local Tracker. This removes the JSON download/upload handoff. It uses the user's ordinary browser session; it does not transfer that session into Docker. This checkpoint verifies transport and staging. Automatic background navigation and canonical approval through this transport are not enabled yet.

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

The host accepts only `stage_capture`, at most 700,000 UTF-8 bytes, and the single installed extension origin. It uses a fixed Docker executable, local named-pipe/Unix-socket endpoint, repository and backend module. Captured text is stdin data, never a command argument or shell program. TCP/SSH/HTTPS Docker endpoints are rejected. There is no new HTTP listener, CORS exception, browser debugging port or credential file. Docker and Python must be available on the local Windows host; Python's standard library is sufficient for the bridge itself.

The backend accepts version 1, one of three exact HTTPS account-history URLs, a timezone-aware capture time and at most 100 consistent platform events. It rejects mixed providers, duplicate identities inside a batch, arbitrary metadata and attempts to supply review actors. It stages evidence through the existing service and records a completed `browser_capture` run with its capture ID, content hash, history URL and observation timestamp. The run/evidence links have `connector_verified=false`. It does not mark the separate Playwright provider authenticated or change its schedule. Existing canonical jobs, applications and history are not changed by this transport.

Resending an identical capture ID is idempotent. Reusing that ID with different content is rejected. A new capture ID containing already-seen event IDs still preserves the first evidence and produces zero new evidence. PostgreSQL serializes these writes with the existing reconciliation advisory lock. SQLite remains a development/test fallback with weaker concurrency behavior.

The manifest includes a stable **public** extension identity key so the native-host allowlist does not depend on a checkout path. No signing private key is stored. `nativeMessaging` is optional and requested only when the user presses Send; ordinary Capture and JSON export retain their existing permissions.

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

Backend tests cover fixed-page validation, provider consistency, frame bounds, partial reads, origin restrictions, local-only endpoints, command/data separation, sanitized errors, original evidence preservation and idempotency on SQLite and PostgreSQL.

Against an **explicitly disposable** Compose database, `COMPOSE_SMOKE_DISPOSABLE=1 python scripts/verify_native_bridge.py` tests real framed process transport into the container and PostgreSQL, three sends, deduplication, review state and unchanged provider health. It uses the generated `.cmd` launcher on Windows and the Python host on Linux. It never registers a host or installs a browser extension. The same check runs in GitHub Actions after Compose persistence tests.

On 2 November 2026, after explicit activation authorization and the owner loading the unpacked extension, a real SEEK Capture/Send reached the personal PostgreSQL database: nine seen, five new evidence records and four duplicates. A fresh private backup was independently restored first. Canonical Jobs/Applications/history remained unchanged at 57/57/111. This verifies the real Chrome transport path; the installer and permission clicks were performed by the owner. It does not establish unattended job-board synchronization. Provider refusals remain authoritative.

## Next verification gate

The real direct-send checkpoint has passed for SEEK. Next add explicitly authorized site permissions, restart-safe scheduling and a bounded queue. Test real history readability, retry deduplication, browser restart and account expiry before enabling high-confidence automatic reconciliation for that collector. Existing Docker-owned-profile authentication and its source-health limitations remain documented separately.

Official references: [Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging), [activeTab's user-action boundary](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab), [installation methods](https://developer.chrome.com/docs/extensions/how-to/distribute/install-extensions).
