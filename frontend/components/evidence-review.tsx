"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { dateLabel, post } from "@/lib/api";
import { statuses } from "@/lib/types";
import type { Job, JobPage } from "@/lib/types";
import type { ExternalEvent } from "@/lib/evidence-types";
import { reviewActorLabel } from "@/lib/evidence-types";
import { api } from "@/lib/api";
import { Badge, ErrorMessage, ExternalLink } from "./ui";
import { Field } from "./fields";

export function EvidenceReview({
  event,
  onSaved,
}: {
  event: ExternalEvent;
  onSaved: () => void;
}) {
  const router = useRouter();
  const [status, setStatus] = useState(
    event.proposed_status ?? event.job?.current_status ?? "Not reviewed",
  );
  const [fields, setFields] = useState(event.proposed_fields);
  const [search, setSearch] = useState("");
  const [jobs, setJobs] = useState<Job[]>([]);
  const [jobId, setJobId] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const reviewed = ["approved", "dismissed"].includes(event.review_status);
  async function run(path: string, data: unknown) {
    setBusy(true);
    setError("");
    try {
      await post(path, data);
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function findJobs() {
    setError("");
    try {
      setJobs(
        (
          await api<JobPage>(
            `/jobs?q=${encodeURIComponent(search)}&page_size=100`,
          )
        ).items,
      );
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <section
      className="panel"
      aria-label={`Evidence ${event.subject || event.provider_event_id}`}
    >
      <div className="detail-chips">
        <Badge>{event.provider}</Badge>
        <Badge>{event.source_type.replaceAll("_", " ")}</Badge>
        <Badge>{event.review_status.replaceAll("_", " ")}</Badge>
      </div>
      <h2>
        {event.job
          ? `${event.job.title} — ${event.job.company}`
          : event.subject || "Unmatched evidence"}
      </h2>
      <p>{event.subject}</p>
      <p>
        Occurred: {dateLabel(event.occurred_at)} · Captured:{" "}
        {dateLabel(event.captured_at)}
      </p>
      {event.sender && (
        <p>
          {event.sender} → {event.recipients.join(", ")}
        </p>
      )}
      <blockquote>
        {event.evidence_excerpt || "No excerpt available."}
      </blockquote>
      <p>
        <strong>{event.match_confidence} confidence</strong>
      </p>
      <ul>
        {event.match_reasons.map((reason) => (
          <li key={reason}>{reason}</li>
        ))}
      </ul>
      <p>
        Current status:{" "}
        <strong>{event.job?.current_status ?? "No matched job"}</strong>
      </p>
      <p>
        Proposed status:{" "}
        <strong>
          {event.proposed_status ?? "Keep current status / review evidence"}
        </strong>
      </p>
      {event.approved_status && (
        <p>
          Approved canonical status at review:{" "}
          <strong>{event.approved_status}</strong>
        </p>
      )}
      {event.source_url && (
        <ExternalLink href={event.resolved_source_url ?? event.source_url}>
          {event.provider === "gmail" ? "Open email" : "Open source"}
        </ExternalLink>
      )}
      {event.job && (
        <p>
          <Link href={`/jobs/${event.job.id}`}>
            View application and evidence history →
          </Link>
        </p>
      )}
      {event.reviewed_at && (
        <p>
          {event.review_status === "approved"
            ? reviewActorLabel(event.review_actor)
            : "Evidence"}{" "}
          {event.review_status} on {dateLabel(event.reviewed_at)}. Provider ID:{" "}
          {event.provider_event_id}
        </p>
      )}
      {event.review_note && <p>Review note: {event.review_note}</p>}
      {error && <ErrorMessage message={error} />}
      {!reviewed && (
        <>
          <details open={!event.job}>
            <summary>Match or change job</summary>
            <Field label="Find job">
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Title, company or location"
              />
            </Field>
            <button className="button" disabled={busy} onClick={findJobs}>
              Search jobs
            </button>
            <Field label="Match job">
              <select value={jobId} onChange={(e) => setJobId(e.target.value)}>
                <option value="">Choose a job</option>
                {jobs.map((job) => (
                  <option key={job.id} value={job.id}>
                    {job.title} — {job.company} · {job.location} ·{" "}
                    {job.application.status}
                  </option>
                ))}
              </select>
            </Field>
            <button
              className="button"
              disabled={busy || !jobId}
              onClick={() =>
                run(`/activity/${event.id}/match`, {
                  revision: event.revision,
                  job_id: jobId,
                })
              }
            >
              Save match
            </button>
            <button
              className="button"
              disabled={busy}
              onClick={() => {
                setBusy(true);
                setError("");
                post<{ batch_id: string }>(`/activity/${event.id}/draft`, {
                  revision: event.revision,
                })
                  .then((result) =>
                    router.push(`/imports?batch=${result.batch_id}`),
                  )
                  .catch((e) => {
                    setError(e.message);
                    setBusy(false);
                  });
              }}
            >
              Create job draft
            </button>
          </details>
          {event.job && (
            <details open>
              <summary>Review the exact changes before approval</summary>
              <Field label="Approved application status">
                <select
                  value={status}
                  onChange={(e) => setStatus(e.target.value as typeof status)}
                >
                  {statuses.map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </Field>
              {Object.entries(fields).map(([key, value]) => (
                <Field label={`Approved ${key.replaceAll("_", " ")}`} key={key}>
                  <input
                    type={
                      key.endsWith("_at") || key.endsWith("_date")
                        ? "date"
                        : "text"
                    }
                    value={value ?? ""}
                    onChange={(e) =>
                      setFields({ ...fields, [key]: e.target.value || null })
                    }
                  />
                </Field>
              ))}
              <p>
                Approval records this evidence and the displayed fields.
                Existing history is retained. Dates that are not shown will
                remain unchanged.
              </p>
              <button
                className="button primary"
                disabled={busy}
                onClick={() =>
                  run(`/activity/${event.id}/approve`, {
                    revision: event.revision,
                    status,
                    fields,
                    review_actor: "user",
                  })
                }
              >
                Approve changes
              </button>
            </details>
          )}
          <button
            className="button"
            disabled={busy}
            onClick={() =>
              run(`/activity/${event.id}/dismiss`, { revision: event.revision })
            }
          >
            Dismiss evidence
          </button>
        </>
      )}
    </section>
  );
}
