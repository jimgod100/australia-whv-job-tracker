"use client";
import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { Plus, ArrowUpRight, ChevronLeft, ChevronRight } from "lucide-react";
import { api, dateLabel, patch } from "@/lib/api";
import {
  priorities,
  statuses,
  type Application,
  type Job,
  type JobPage,
} from "@/lib/types";
import { Badge, Empty, ErrorMessage, PageHeader, statusTone } from "./ui";
import { JobFilters } from "./job-filters";

export function JobList({ applications = false }: { applications?: boolean }) {
  const searchParams = useSearchParams();
  const [filters, setFilters] = useState<Record<string, string>>(() =>
    Object.fromEntries(searchParams),
  );
  const [data, setData] = useState<JobPage | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const query = new URLSearchParams(
    Object.entries(filters).filter(([, v]) => v),
  ).toString();
  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      api<JobPage>(`/jobs?${query}`)
        .then((result) => {
          if (active) {
            setData(result);
            setError("");
          }
        })
        .catch((e) => {
          if (active) setError(e.message);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 200);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [query, revision]);
  const change = useCallback((key: string, value: string) => {
    setLoading(true);
    setFilters((old) =>
      key === "reset"
        ? {}
        : { ...old, [key]: value, ...(key !== "page" ? { page: "1" } : {}) },
    );
  }, []);
  async function update(
    job: Job,
    kind: "status" | "priority" | "archive",
    value: string,
  ) {
    setBusy(job.id);
    setError("");
    try {
      if (kind === "status")
        await patch<Application>(`/applications/${job.application.id}`, {
          status: value,
        });
      else
        await patch<Job>(
          `/jobs/${job.id}`,
          kind === "priority"
            ? { priority: value }
            : { archived: !job.archived },
        );
      setRevision((r) => r + 1);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }
  return (
    <>
      <PageHeader
        eyebrow="SOUTH AUSTRALIA & BEYOND"
        title={applications ? "Your applications" : "Your opportunities"}
        description={
          applications
            ? "Keep each application moving, from interested to offer."
            : "One shortlist. Every source, assessment and next step."
        }
        action={
          <div className="import-actions">
            <Link href="/imports" className="button">
              Import jobs
            </Link>
            <Link href="/jobs/new" className="button primary">
              <Plus size={18} />
              Add a job
            </Link>
          </div>
        }
      />
      <JobFilters filters={filters} onChange={change} />
      {error && <ErrorMessage message={error} />}
      <div className="results-heading">
        <span>
          {data
            ? `${data.total} ${applications ? "application records" : "opportunities"}`
            : "Loading…"}
        </span>
        <span className="muted">
          {loading ? "Updating…" : "Quick changes save automatically"}
        </span>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Opportunity</th>
              <th>{applications ? "Applied / follow-up" : "Location"}</th>
              <th>{applications ? "Documents" : "Specified work"}</th>
              <th>March 2027</th>
              <th>Priority</th>
              <th>Application</th>
              <th>
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {data?.items.map((job) => (
              <tr key={job.id}>
                <td>
                  <Link className="table-title" href={`/jobs/${job.id}`}>
                    {job.title}
                    <ArrowUpRight size={14} />
                  </Link>
                  <span className="cell-meta">{job.company}</span>
                  {job.attention?.map((flag) => (
                    <span className="cell-meta" key={flag}>
                      {flag}
                    </span>
                  ))}
                  <span className="cell-meta">
                    {job.source}
                    {job.is_demo && " · Demo"}
                  </span>
                </td>
                <td>
                  {applications ? (
                    <>
                      <span>{dateLabel(job.application.applied_at)}</span>
                      <span className="cell-meta">
                        Follow-up: {dateLabel(job.application.follow_up_date)}
                      </span>
                    </>
                  ) : (
                    <>
                      <span>{job.region || job.location}</span>
                      <span className="cell-meta">
                        {job.location} · {job.postcode || "No postcode"}
                      </span>
                    </>
                  )}
                </td>
                <td>
                  {applications ? (
                    <>
                      <span className="cell-meta">
                        CV: {job.application.resume_version || "Not recorded"}
                      </span>
                      <span className="cell-meta">
                        Letter:{" "}
                        {job.application.cover_letter_version || "Not recorded"}
                      </span>
                    </>
                  ) : (
                    <Badge tone={statusTone(job.specified_work_status)}>
                      {job.specified_work_status}
                    </Badge>
                  )}
                </td>
                <td>
                  <Badge tone={statusTone(job.march_2027_suitability)}>
                    {job.march_2027_suitability}
                  </Badge>
                </td>
                <td>
                  <select
                    aria-label={`Priority for ${job.title}`}
                    value={job.priority}
                    disabled={busy === job.id}
                    onChange={(e) =>
                      void update(job, "priority", e.target.value)
                    }
                  >
                    {priorities.map((p) => (
                      <option key={p}>{p}</option>
                    ))}
                  </select>
                </td>
                <td>
                  <select
                    aria-label={`Status for ${job.title}`}
                    value={job.application.status}
                    disabled={busy === job.id}
                    onChange={(e) => void update(job, "status", e.target.value)}
                  >
                    {statuses.map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </select>
                </td>
                <td>
                  <button
                    className="text-button"
                    disabled={busy === job.id}
                    onClick={() => void update(job, "archive", "")}
                  >
                    {job.archived ? "Restore" : "Archive"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!loading && data?.items.length === 0 && (
          <Empty title="No matching opportunities">
            Adjust your filters or add a job to start tracking.
          </Empty>
        )}
      </div>
      {data && (
        <div className="pagination">
          <span>
            Page {data.page} of{" "}
            {Math.max(1, Math.ceil(data.total / data.page_size))}
          </span>
          <div>
            <button
              className="button small"
              disabled={data.page <= 1 || loading}
              onClick={() => change("page", String(data.page - 1))}
            >
              <ChevronLeft size={16} />
              Previous
            </button>
            <button
              className="button small"
              disabled={data.page * data.page_size >= data.total || loading}
              onClick={() => change("page", String(data.page + 1))}
            >
              Next
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      )}
    </>
  );
}
