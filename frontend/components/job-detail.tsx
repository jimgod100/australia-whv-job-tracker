"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Pencil } from "lucide-react";
import { api, dateLabel } from "@/lib/api";
import type { DocumentVersion, Job } from "@/lib/types";
import { ApplicationEditor } from "./application-editor";
import { EvidenceTimeline } from "./evidence-timeline";
import { DuplicateReview } from "./duplicate-review";
import { JobForm } from "./job-form";
import {
  Badge,
  ErrorMessage,
  ExternalLink,
  PageHeader,
  statusTone,
} from "./ui";

const yesNo = (value: boolean | null) =>
  value == null ? "Unknown" : value ? "Yes" : "No";
export function JobDetail({ id }: { id: string }) {
  const [job, setJob] = useState<Job | null>(null);
  const [documents, setDocuments] = useState<DocumentVersion[]>([]);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);
  const refresh = useCallback(() => {
    api<Job>(`/jobs/${id}`)
      .then(setJob)
      .catch((e) => setError(e.message));
  }, [id]);
  useEffect(() => {
    api<Job>(`/jobs/${id}`)
      .then(setJob)
      .catch((e) => setError(e.message));
    api<DocumentVersion[]>("/documents")
      .then(setDocuments)
      .catch((e) => setError(e.message));
  }, [id]);
  return (
    <>
      <Link className="back-link" href="/jobs">
        <ArrowLeft size={16} />
        All opportunities
      </Link>
      {error && <ErrorMessage message={error} />}{" "}
      {!job && !error && <p role="status">Loading job…</p>}
      {job && (
        <>
          <PageHeader
            eyebrow={`${job.category}${job.is_demo ? " · FICTIONAL DEMO" : ""}`}
            title={job.title}
            description={`${job.company} · ${job.location}, ${job.state} ${job.postcode ?? ""}`}
            action={
              <button className="button" onClick={() => setEditing(!editing)}>
                <Pencil size={16} />
                {editing ? "Close editor" : "Edit job"}
              </button>
            }
          />
          {job.attention?.map((flag) => (
            <p className="notice" key={flag}>
              {flag}
            </p>
          ))}
          {job.merged_into_id && (
            <div className="notice">
              This record was merged.{" "}
              <Link href={`/jobs/${job.merged_into_id}`}>
                Open the surviving job →
              </Link>
            </div>
          )}
          {editing ? (
            <JobForm
              job={job}
              onSaved={() => {
                setEditing(false);
                refresh();
              }}
            />
          ) : (
            <>
              <div className="detail-chips">
                <Badge tone={statusTone(job.priority)}>
                  {job.priority} priority
                </Badge>
                <Badge>
                  {job.employment_type || "Employment type unknown"}
                </Badge>
                <Badge>{job.salary_text || "Pay not stated"}</Badge>
                {job.archived && <Badge tone="red">Archived</Badge>}
              </div>
              <DuplicateReview
                duplicates={job.duplicates ?? []}
                jobId={job.id}
                onChanged={refresh}
              />
              <div className="detail-grid">
                <div className="detail-main">
                  <section className="panel">
                    <h2>Job information</h2>
                    <p className="preserve-lines">
                      {job.description || "No description recorded."}
                    </p>
                    <dl className="facts">
                      {[
                        ["Region", job.region || "Not specified"],
                        ["Posted", dateLabel(job.date_posted)],
                        ["Discovered", dateLabel(job.date_discovered)],
                        ["Closing date", dateLabel(job.closing_date)],
                        ["Start date", dateLabel(job.start_date)],
                        ["Accommodation", yesNo(job.accommodation_available)],
                        ["Transport required", yesNo(job.transport_required)],
                        ["Own vehicle", yesNo(job.own_vehicle_required)],
                        [
                          "Driver’s licence",
                          yesNo(job.drivers_licence_required),
                        ],
                      ].map(([k, v]) => (
                        <div key={k}>
                          <dt>{k}</dt>
                          <dd>{v}</dd>
                        </div>
                      ))}
                    </dl>
                  </section>
                  {!job.merged_into_id && (
                    <ApplicationEditor
                      key={job.application.id}
                      application={job.application}
                      documents={documents}
                      onSaved={(application) => setJob({ ...job, application })}
                    />
                  )}
                  <section className="panel">
                    <h2>Notes</h2>
                    <p className="preserve-lines">
                      {job.notes ||
                        "No personal notes yet. Use Edit job to add them."}
                    </p>
                  </section>
                  <section className="panel">
                    <h2>Sources / evidence</h2>
                    {job.sources.map((source) => (
                      <div className="source-card" key={source.id}>
                        <ExternalLink href={source.url}>
                          {source.source}
                        </ExternalLink>
                        <small>Captured {dateLabel(source.captured_at)}</small>
                        {source.url && <p className="url-text">{source.url}</p>}
                        <details>
                          <summary>Original advertisement text</summary>
                          <p className="preserve-lines">
                            {source.raw_text || "No copied text supplied."}
                          </p>
                        </details>
                      </div>
                    ))}
                  </section>
                  {!!job.merged_records?.length && (
                    <section className="panel">
                      <h2>Retained merged records</h2>
                      <p className="muted">
                        These applications are preserved separately and excluded
                        from active analytics.
                      </p>
                      {job.merged_records.map((j) => (
                        <details key={j.id}>
                          <summary>
                            {j.title} · {j.application.status}
                          </summary>
                          <Link href={`/jobs/${j.id}`}>
                            Open original record →
                          </Link>
                          <p className="preserve-lines">
                            {j.application.notes}
                          </p>
                          <pre>
                            {JSON.stringify(j.application.history, null, 2)}
                          </pre>
                        </details>
                      ))}
                    </section>
                  )}
                </div>
                <aside className="detail-aside">
                  <EvidenceTimeline key={job.updated_at} jobId={job.id} />
                  <section className="panel">
                    <h2>WHV suitability</h2>
                    <Badge tone={job.whv_accepted ? "green" : "neutral"}>
                      {job.whv_accepted == null
                        ? "Not verified"
                        : job.whv_accepted
                          ? "WHV accepted"
                          : "WHV not accepted"}
                    </Badge>
                    <p className="preserve-lines">
                      {job.whv_evidence || "No employer evidence recorded."}
                    </p>
                  </section>
                  <section className="panel assessment">
                    <h2>Specified work assessment</h2>
                    <Badge tone={statusTone(job.specified_work_status)}>
                      {job.specified_work_status}
                    </Badge>
                    <p className="preserve-lines">
                      {job.specified_work_reason}
                    </p>
                    <dl className="facts">
                      <div>
                        <dt>Visa subclass</dt>
                        <dd>{job.visa_subclass}</dd>
                      </div>
                      <div>
                        <dt>Assessed</dt>
                        <dd>{dateLabel(job.assessed_at)}</dd>
                      </div>
                    </dl>
                    <h3>Evidence / source</h3>
                    <p className="preserve-lines">
                      {job.specified_work_source ||
                        "No verified source recorded."}
                    </p>
                    <div className="assessment-note">
                      Recorded user assessment, not a visa determination.
                      Regional location alone is insufficient.
                    </div>
                  </section>
                  <section className="panel">
                    <h2>March 2027 suitability</h2>
                    <Badge tone={statusTone(job.march_2027_suitability)}>
                      {job.march_2027_suitability}
                    </Badge>
                    <p className="preserve-lines">{job.march_2027_reason}</p>
                  </section>
                </aside>
              </div>
            </>
          )}
        </>
      )}
    </>
  );
}
