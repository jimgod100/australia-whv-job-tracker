import { providerLabels, type SyncProvider } from "@/lib/sync-types";

export type AuthSession = {
  id?: string;
  provider?: SyncProvider;
  status: string;
  expires_at?: string;
  viewer_url?: string | null;
  error_message?: string | null;
};

export function SyncAuthentication({
  session,
  busy,
  onVerify,
  onCancel,
}: {
  session: AuthSession;
  busy: boolean;
  onVerify: () => void;
  onCancel: () => void;
}) {
  if (!session.id || !session.provider) return null;
  const active = ["queued", "starting", "awaiting_user", "validating"].includes(
    session.status,
  );
  return (
    <section className="panel">
      <h2>{providerLabels[session.provider]} authentication</h2>
      <p>Status: {session.status.replaceAll("_", " ")}</p>
      {session.error_message && <p role="status">{session.error_message}</p>}
      {active && (
        <>
          <p>
            Sign in yourself in the local browser. Complete any MFA or security
            check there. Password saving is disabled. After sign-in, verify
            application-history access to close the browser and resume checks.
          </p>
          <p className="muted">
            This isolated browser uses the worker&apos;s persistent session.
            Other open browser sessions are kept separate. The window expires
            after 15 minutes.
          </p>
          {session.viewer_url && (
            <a
              className="button primary"
              href={session.viewer_url}
              target="_blank"
              rel="noopener noreferrer"
              referrerPolicy="no-referrer"
            >
              Open local sign-in browser
            </a>
          )}
          {session.status === "awaiting_user" && (
            <button className="button" disabled={busy} onClick={onVerify}>
              Verify history & close browser
            </button>
          )}
          <button className="button" disabled={busy} onClick={onCancel}>
            Cancel authentication
          </button>
        </>
      )}
      {session.status === "completed" && (
        <p>
          Application-history access verified. The persistent session is ready
          for future checks.
        </p>
      )}
    </section>
  );
}
