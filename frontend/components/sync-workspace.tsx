"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Field } from "@/components/fields";
import { ErrorMessage, PageHeader } from "@/components/ui";
import { SyncReport } from "@/components/sync-report";
import { SyncSourceCard, timeLabel } from "@/components/sync-source";
import {
  SyncAuthentication,
  type AuthSession,
} from "@/components/sync-authentication";
import { api, patch, post } from "@/lib/api";
import type {
  HistoricalSummary,
  SyncProvider,
  SyncRun,
  SyncSource,
} from "@/lib/sync-types";

export function SyncWorkspace() {
  const [sources, setSources] = useState<SyncSource[]>([]);
  const [heartbeat, setHeartbeat] = useState<string | null>(null);
  const [runs, setRuns] = useState<SyncRun[]>([]);
  const [summary, setSummary] = useState<HistoricalSummary | null>(null);
  const [authentication, setAuthentication] = useState<AuthSession>({
    status: "none",
  });
  const [since, setSince] = useState(() =>
    new Date(Date.now() - 180 * 86400000).toISOString().slice(0, 10),
  );
  const [observedAt, setObservedAt] = useState(0);
  const [maximum, setMaximum] = useState(500);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const load = useCallback(async () => {
    const [state, history, report, auth] = await Promise.all([
      api<{ items: SyncSource[]; worker_last_heartbeat: string | null }>(
        "/sync/sources",
      ),
      api<{ items: SyncRun[] }>("/sync/runs"),
      api<HistoricalSummary>("/sync/reconciliation-summary"),
      api<AuthSession>("/sync/authentication-current"),
    ]);
    setSources(state.items);
    setHeartbeat(state.worker_last_heartbeat);
    setRuns(history.items);
    setSummary(report);
    setAuthentication(auth);
  }, []);
  useEffect(() => {
    let active = true;
    const refresh = () => {
      setObservedAt(Date.now());
      return load().catch((e: Error) => {
        if (active) setError(e.message);
      });
    };
    void refresh();
    const timer = window.setInterval(refresh, 10000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [load]);
  async function action(task: () => Promise<unknown>, success: string) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await task();
      setMessage(success);
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function authenticate(provider: SyncProvider) {
    if (provider === "gmail") {
      await action(async () => {
        const result = await post<{ authorization_url: string }>(
          "/gmail/oauth/start",
          {},
        );
        window.location.assign(result.authorization_url);
      }, "Opening read-only Gmail authorization.");
    } else {
      await action(
        () => post(`/sync/sources/${provider}/authenticate`, {}),
        "Local authentication requested. The browser will open when the worker is ready.",
      );
    }
  }
  const gmail = sources.find((source) => source.provider === "gmail");
  const workerFresh =
    heartbeat && observedAt - new Date(heartbeat).getTime() < 600000;
  return (
    <>
      <PageHeader
        eyebrow="APPLICATION EVIDENCE"
        title="Sources / Sync"
        description="Read-only background checks. Deterministic evidence can update your timeline; uncertain evidence stays in Activity Inbox."
        action={
          <Link className="button" href="/activity">
            Review activity
          </Link>
        }
      />
      {error && <ErrorMessage message={error} />}
      {message && <p role="status">{message}</p>}
      <section className="panel">
        <p>
          Worker: {workerFresh ? "Running" : "Not recently observed"} · Last
          heartbeat: {timeLabel(heartbeat)}
        </p>
        <p className="muted">
          Provider failures are isolated. Enable each source deliberately. Gmail
          checks every 20 minutes, SEEK and Indeed every 3 hours, Backpacker
          every 6 hours by default.
        </p>
      </section>
      <SyncAuthentication
        session={authentication}
        busy={busy}
        onVerify={() =>
          action(
            () => post(`/sync/authentication/${authentication.id}/verify`, {}),
            "Checking authenticated history access.",
          )
        }
        onCancel={() =>
          action(
            () => post(`/sync/authentication/${authentication.id}/cancel`, {}),
            "Closing the authentication browser.",
          )
        }
      />
      <section className="panel">
        <h2>Gmail historical backfill</h2>
        <p>
          Explicitly search Sent and Inbox across several job-search strategies.
          Collection finishes before dated evidence is reconciled in order.
        </p>
        <div className="detail-chips">
          {[30, 90, 180, 365].map((days) => (
            <button
              className="button"
              key={days}
              disabled={busy}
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
          <button
            className="button"
            disabled={busy}
            onClick={() =>
              setSince(
                new Date(Date.now() - 3650 * 86400000)
                  .toISOString()
                  .slice(0, 10),
              )
            }
          >
            Full available scope (up to 10 years)
          </button>
        </div>
        <div className="form-grid">
          <Field label="Gmail historical start">
            <input
              type="date"
              value={since}
              required
              onChange={(e) => setSince(e.target.value)}
            />
          </Field>
          <Field label="Maximum distinct messages">
            <input
              type="number"
              min={1}
              max={2000}
              value={maximum}
              onChange={(e) => setMaximum(Number(e.target.value))}
            />
          </Field>
        </div>
        <p className="muted">
          At most {maximum} distinct messages; reaching the limit is reported as
          partial coverage. No attachment bytes are downloaded. This does not
          determine visa eligibility.
        </p>
        <button
          className="button primary"
          disabled={
            busy ||
            !gmail?.enabled ||
            gmail.requires_reauthentication ||
            !since ||
            maximum < 1 ||
            maximum > 2000
          }
          onClick={() =>
            action(
              () =>
                post("/sync/sources/gmail/run", {
                  since,
                  max_records: maximum,
                  historical: true,
                }),
              "Historical backfill queued; the worker will process bounded pages.",
            )
          }
        >
          Start Gmail backfill
        </button>
      </section>
      <div className="form-grid">
        {sources.map((source) => (
          <SyncSourceCard
            source={source}
            observedAt={observedAt}
            key={source.provider}
            busy={busy}
            onToggle={() =>
              action(
                () =>
                  patch(`/sync/sources/${source.provider}`, {
                    enabled: !source.enabled,
                  }),
                "Provider setting saved.",
              )
            }
            onRun={() =>
              action(
                () =>
                  post(`/sync/sources/${source.provider}/run`, {
                    historical: source.provider !== "gmail",
                    max_records: maximum,
                  }),
                "Sync queued.",
              )
            }
            onUseOwned={() =>
              action(
                () =>
                  patch(`/sync/sources/${source.provider}`, {
                    enabled: false,
                    collector: "owned_browser",
                  }),
                "Switched to Docker browser; connect before enabling.",
              )
            }
            onAuthenticate={() => authenticate(source.provider)}
          />
        ))}
      </div>
      {summary && <SyncReport summary={summary} />}
      <section className="panel">
        <h2>Recent runs</h2>
        {runs.length === 0 ? (
          <p>No runs yet.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Provider</th>
                  <th>Kind</th>
                  <th>Started</th>
                  <th>Status</th>
                  <th>Processed / new</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <tr key={run.id}>
                    <td>{run.provider}</td>
                    <td>{run.kind}</td>
                    <td>{timeLabel(run.created_at)}</td>
                    <td>
                      {run.status}
                      {run.error_message && <p>{run.error_message}</p>}
                    </td>
                    <td>
                      {run.counts.seen ?? 0} / {run.counts.created ?? 0}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
