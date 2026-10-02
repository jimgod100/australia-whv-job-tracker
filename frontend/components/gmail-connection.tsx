"use client";
import { useEffect, useState } from "react";
import { api, dateLabel, post } from "@/lib/api";
import { ErrorMessage } from "./ui";
import { Field } from "./fields";

type GmailStatus = {
  enabled: boolean;
  connected: boolean;
  last_successful_sync?: string;
  has_more?: boolean;
  pending_query?: string;
};
export function GmailConnection({ onSynced }: { onSynced: () => void }) {
  const [status, setStatus] = useState<GmailStatus | null>(null);
  const [since, setSince] = useState("");
  const [query, setQuery] = useState(
    "{application applied interview position recruitment careers resume CV}",
  );
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api<GmailStatus>("/gmail/status")
      .then((result) => {
        setStatus(result);
        if (result.pending_query) setQuery(result.pending_query);
      })
      .catch((e) => setError(e.message));
  }, []);
  async function run(task: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await task();
      setStatus(await api<GmailStatus>("/gmail/status"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="panel">
      <h2>Gmail evidence</h2>
      <p>
        Read-only Sent and Inbox access. Each bounded page becomes review
        proposals; no email is sent or changed.
      </p>
      {error && <ErrorMessage message={error} />}
      {message && <p role="status">{message}</p>}
      {status && !status.enabled && (
        <p>
          Gmail is disabled. Configure the backend OAuth environment using
          docs/gmail-integration.md, then enable it.
        </p>
      )}
      {status?.enabled && !status.connected && (
        <button
          className="button"
          disabled={busy}
          onClick={() =>
            run(async () => {
              const result = await post<{ authorization_url: string }>(
                "/gmail/oauth/start",
                {},
              );
              window.location.assign(result.authorization_url);
            })
          }
        >
          Connect Gmail read-only
        </button>
      )}
      {status?.connected && (
        <>
          <p>
            Connected · Last completed sync:{" "}
            {dateLabel(status.last_successful_sync)}
          </p>
          <div className="detail-chips">
            {[30, 90].map((days) => (
              <button
                className="button"
                disabled={busy || status.has_more}
                key={days}
                onClick={() =>
                  setSince(
                    new Date(Date.now() - days * 86400000)
                      .toISOString()
                      .slice(0, 10),
                  )
                }
              >
                Last {days} days
              </button>
            ))}
          </div>
          <div className="form-grid">
            <Field label="Historical sync from">
              <input
                type="date"
                disabled={status.has_more}
                value={since}
                onChange={(e) => setSince(e.target.value)}
              />
            </Field>
            <Field label="Gmail job-search query">
              <input
                disabled={status.has_more}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                maxLength={500}
              />
            </Field>
          </div>
          <p>
            Leave the date blank for incremental sync (or the last 30 days on
            first sync). At most ten messages are examined per page.
          </p>
          <button
            className="button primary"
            disabled={busy}
            onClick={() =>
              run(async () => {
                const result = await post<{
                  created: number;
                  examined: number;
                  has_more: boolean;
                }>("/gmail/sync", {
                  query,
                  since: status.has_more ? null : since || null,
                });
                setMessage(
                  `${result.examined} messages examined; ${result.created} new proposals. ${result.has_more ? "More pages available." : "Sync complete."}`,
                );
                if (!result.has_more) setSince("");
                onSynced();
              })
            }
          >
            {busy ? "Working…" : status.has_more ? "Continue sync" : "Sync now"}
          </button>
          <button
            className="button"
            disabled={busy}
            onClick={() =>
              run(async () => {
                const result = await post<{ revoked: boolean }>(
                  "/gmail/disconnect",
                  {},
                );
                setMessage(
                  result.revoked
                    ? "Disconnected and Google authorization revoked. Evidence retained."
                    : "Local credentials removed. Google revocation could not be confirmed; remove access in your Google account. Evidence retained.",
                );
              })
            }
          >
            Disconnect Gmail
          </button>
        </>
      )}
    </section>
  );
}
