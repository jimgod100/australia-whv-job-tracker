import { Badge, statusTone } from "@/components/ui";
import { providerLabels, type SyncSource } from "@/lib/sync-types";

export function timeLabel(value: string | null) {
  return value ? new Date(value).toLocaleString("en-AU") : "Not yet";
}

export function SyncSourceCard({
  source,
  observedAt,
  busy,
  onToggle,
  onRun,
  onAuthenticate,
  onUseOwned,
}: {
  source: SyncSource;
  observedAt: number;
  busy: boolean;
  onToggle: () => void;
  onRun: () => void;
  onAuthenticate: () => void;
  onUseOwned: () => void;
}) {
  const ordinary = source.collector === "ordinary_chrome";
  const browserFresh =
    source.collector_last_seen_at &&
    observedAt - new Date(source.collector_last_seen_at).getTime() < 3600000;
  const historyUrls = {
    seek: "https://au.seek.com/my-activity/applied-jobs",
    indeed: "https://myjobs.indeed.com/",
    backpacker_jobboard: "https://www.backpackerjobboard.com.au/applications/",
    gmail: "https://mail.google.com/",
  };
  return (
    <section className="panel">
      <h2>
        {providerLabels[source.provider]}{" "}
        <Badge
          tone={statusTone(
            source.auth_status === "connected" ? "Good" : "Unknown",
          )}
        >
          {source.auth_status.replaceAll("_", " ")}
        </Badge>
      </h2>
      <p className="muted">
        Collector:{" "}
        {ordinary
          ? "Ordinary Chrome extension"
          : source.provider === "gmail"
            ? "Read-only Gmail API"
            : "Docker-owned browser"}
      </p>
      {ordinary && (
        <p className="muted">
          Last Chrome contact:{" "}
          {timeLabel(source.collector_last_seen_at ?? null)}. Keep Chrome and
          Docker running. A stale contact means background checks may not be
          running.
        </p>
      )}
      {ordinary && source.enabled && !browserFresh && (
        <p role="status">
          Chrome collector not recently observed. Open ordinary Chrome and check
          the extension permissions and local Tracker connection.
        </p>
      )}
      <dl className="facts">
        <div>
          <dt>Last attempt</dt>
          <dd>{timeLabel(source.last_attempt_at)}</dd>
        </div>
        <div>
          <dt>Last completed sync</dt>
          <dd>{timeLabel(source.last_success_at)}</dd>
        </div>
        <div>
          <dt>Next scheduled check</dt>
          <dd>{source.enabled ? timeLabel(source.next_run_at) : "Disabled"}</dd>
        </div>
        <div>
          <dt>Latest run</dt>
          <dd>
            {source.records_seen} processed · {source.records_created} new ·{" "}
            {source.records_updated} reconciled
          </dd>
        </div>
        <div>
          <dt>Consecutive failures</dt>
          <dd>{source.consecutive_failures}</dd>
        </div>
      </dl>
      {source.last_error_message && (
        <p role="status">{source.last_error_message}</p>
      )}
      <div className="detail-chips">
        <button className="button" disabled={busy} onClick={onToggle}>
          {source.enabled ? "Disable" : "Enable"}{" "}
          {providerLabels[source.provider]}
        </button>
        <button
          className="button"
          disabled={busy || !source.enabled || source.requires_reauthentication}
          onClick={onRun}
        >
          Sync {providerLabels[source.provider]} now
        </button>
        {ordinary ? (
          <>
            <a
              className="button"
              href={historyUrls[source.provider]}
              target="_blank"
              rel="noreferrer"
            >
              Open {providerLabels[source.provider]} history
            </a>
            <button className="button" disabled={busy} onClick={onUseOwned}>
              Use Docker browser for {providerLabels[source.provider]}
            </button>
          </>
        ) : (
          <button className="button" disabled={busy} onClick={onAuthenticate}>
            {source.auth_status === "connected" ? "Re-authenticate" : "Connect"}{" "}
            {providerLabels[source.provider]}
          </button>
        )}
      </div>
      {ordinary && (
        <p className="muted">
          Sign in on the normal provider page when required, then press
          Reconnect in the Chrome extension. Only deterministic evidence may
          update your timeline.
        </p>
      )}
    </section>
  );
}
