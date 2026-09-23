"use client";
import { useState } from "react";
import Link from "next/link";
import { post } from "@/lib/api";
import type { Duplicate } from "@/lib/types";
import { ErrorMessage } from "./ui";

export function DuplicateReview({
  duplicates,
  jobId,
  onChanged,
}: {
  duplicates: Duplicate[];
  jobId: string;
  onChanged: () => void;
}) {
  const [confirm, setConfirm] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function resolve(id: string, merge: boolean) {
    setBusy(true);
    setError("");
    try {
      await post(
        `/duplicates/${id}/${merge ? "merge" : "dismiss"}`,
        merge ? { keep_job_id: jobId } : {},
      );
      setConfirm(null);
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  if (!duplicates.length) return null;
  return (
    <section className="panel duplicate-panel">
      <h2>
        Potential duplicate{duplicates.length > 1 ? "s" : ""} · review required
      </h2>
      {error && <ErrorMessage message={error} />}
      <p className="muted">
        These may be syndicated listings or a different recruitment round.
        Nothing has been deleted.
      </p>
      {duplicates.map((d) => (
        <div className="duplicate-item" key={d.id}>
          <Link
            className="external-link"
            href={`/jobs/${d.job_id === jobId ? d.candidate_id : d.job_id}`}
          >
            Compare matching job →
          </Link>
          <ul>
            {d.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
          {confirm === d.id ? (
            <div className="merge-confirm">
              <p>
                Keep this job and its current application. Sources will be
                copied; the other job will be archived with its original
                application and history retained.
              </p>
              <button
                className="button primary small"
                disabled={busy}
                onClick={() => void resolve(d.id, true)}
              >
                Confirm merge into this job
              </button>
              <button className="button small" onClick={() => setConfirm(null)}>
                Cancel
              </button>
            </div>
          ) : (
            <div className="row-actions">
              <button className="button small" onClick={() => setConfirm(d.id)}>
                Merge into this job
              </button>
              <button
                className="button small"
                disabled={busy}
                onClick={() => void resolve(d.id, false)}
              >
                Different jobs
              </button>
            </div>
          )}
        </div>
      ))}
    </section>
  );
}
