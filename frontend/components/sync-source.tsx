import { Badge, statusTone } from "@/components/ui";
import { providerLabels, type SyncSource } from "@/lib/sync-types";

export function timeLabel(value: string | null) {
  return value ? new Date(value).toLocaleString("en-AU") : "Not yet";
}

export function SyncSourceCard({
  source,
  busy,
  onToggle,
  onRun,
  onAuthenticate,
}: {
  source: SyncSource;
  busy: boolean;
  onToggle: () => void;
  onRun: () => void;
  onAuthenticate: () => void;
}) {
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
      <dl className="info-grid">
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
        <button className="button" disabled={busy} onClick={onAuthenticate}>
          {source.auth_status === "connected" ? "Re-authenticate" : "Connect"}{" "}
          {providerLabels[source.provider]}
        </button>
      </div>
    </section>
  );
}
