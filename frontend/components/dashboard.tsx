"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { Plus, ArrowRight, Clock3, ArrowUpRight } from "lucide-react";
import { api, dateLabel } from "@/lib/api";
import type { Summary } from "@/lib/types";
import { Badge, Empty, ErrorMessage, PageHeader, statusTone } from "./ui";

export function Breakdown({
  title,
  values,
}: {
  title: string;
  values: Record<string, number>;
}) {
  const max = Math.max(...Object.values(values), 1);
  return (
    <section className="panel breakdown">
      <h2>{title}</h2>
      {Object.keys(values).length === 0 ? (
        <p className="muted">Add jobs to see a breakdown.</p>
      ) : (
        Object.entries(values)
          .sort((a, b) => b[1] - a[1])
          .map(([label, count]) => (
            <div className="bar-row" key={label}>
              <div>
                <span>{label}</span>
                <strong>{count}</strong>
              </div>
              <div className="bar-track">
                <div style={{ width: `${(count / max) * 100}%` }} />
              </div>
            </div>
          ))
      )}
    </section>
  );
}

export function Dashboard({
  analyticsOnly = false,
}: {
  analyticsOnly?: boolean;
}) {
  const [data, setData] = useState<Summary | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Summary>("/analytics/summary")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);
  return (
    <>
      <PageHeader
        eyebrow="YOUR NEXT CHAPTER"
        title={
          analyticsOnly ? "Job search analytics" : "Your search, at a glance."
        }
        description="A clear view of your South Australia opportunities."
        action={
          <Link className="button primary" href="/jobs/new">
            <Plus size={18} />
            Add a job
          </Link>
        }
      />
      {error && <ErrorMessage message={error} />}
      {!data && !error && <p role="status">Loading your workspace…</p>}
      {data && (
        <>
          <div className="arrival-strip">
            <div>
              <span className="eyebrow">THE PLAN</span>
              <strong>
                South Australia <ArrowRight size={18} /> March 2027
              </strong>
            </div>
            <span>
              Build your shortlist. Verify the details. Make your move.
            </span>
          </div>
          <div className="stats-grid">
            {(
              [
                ["Discovered", data.total, "all"],
                ["New jobs", data.new, "Not reviewed"],
                ["Interested", data.interested, "Interested"],
                ["Applied", data.applied, "Applied"],
                ["Interviews", data.interviews, "Interview"],
                ["Rejections", data.rejections, "Rejected"],
                ["Offers", data.offers, "Offer"],
              ] as const
            ).map(([label, count, status]) => (
              <Link
                href={`/jobs${status === "all" ? "" : status === "Applied" ? "?submitted=true" : status === "Offer" ? "?offers=true" : `?status=${encodeURIComponent(status)}`}`}
                className="stat"
                key={label}
              >
                <span>
                  {label}
                  <ArrowUpRight size={15} />
                </span>
                <strong>{count.toString().padStart(2, "0")}</strong>
              </Link>
            ))}
          </div>
          <div className="momentum">
            <div>
              <span className="tiny-label">THIS WEEK</span>
              <strong>{data.applications_this_week} applications sent</strong>
            </div>
            <div>
              <span className="tiny-label">RESPONSE RATE</span>
              <strong>
                {data.response_rate}%{" "}
                <small>
                  {data.response_numerator} of {data.response_denominator}{" "}
                  applications
                </small>
              </strong>
            </div>
            <p>
              Responses include interviews, rejections and offers. Based on
              recorded response dates.
            </p>
          </div>
          {!analyticsOnly && (
            <div className="dashboard-columns">
              <section className="panel">
                <div className="section-heading">
                  <h2>Recently discovered</h2>
                  <Link href="/jobs">
                    All jobs <ArrowRight size={16} />
                  </Link>
                </div>
                {data.recent_jobs.length ? (
                  data.recent_jobs.map((job) => (
                    <Link
                      key={job.id}
                      href={`/jobs/${job.id}`}
                      className="recent-job"
                    >
                      <span className="company-monogram">
                        {job.company
                          .replace("Demo · ", "")
                          .split(" ")
                          .slice(0, 2)
                          .map((x) => x[0])
                          .join("")}
                      </span>
                      <span className="job-title">
                        <strong>{job.title}</strong>
                        <small>
                          {job.company} · {job.region || job.location}
                          {job.is_demo ? " · Demo" : ""}
                        </small>
                      </span>
                      <Badge tone={statusTone(job.priority)}>
                        {job.priority}
                      </Badge>
                      <ArrowUpRight size={17} />
                    </Link>
                  ))
                ) : (
                  <Empty title="Your search starts here">
                    Save your first opportunity with Add a job.
                  </Empty>
                )}
              </section>
              <section className="panel follow-ups">
                <div className="section-heading">
                  <h2>
                    <Clock3 size={18} />
                    Follow-ups
                  </h2>
                  <Badge>{data.follow_ups.length}</Badge>
                </div>
                <p className="muted">
                  Overdue and coming up in the next 7 days
                </p>
                {data.follow_ups.length ? (
                  data.follow_ups.slice(0, 5).map((job) => (
                    <Link
                      href={`/jobs/${job.id}`}
                      className="follow-up"
                      key={job.id}
                    >
                      <strong>{job.company}</strong>
                      <span>{job.title}</span>
                      <small>
                        {dateLabel(job.application.follow_up_date)}{" "}
                        <ArrowRight size={14} />
                      </small>
                    </Link>
                  ))
                ) : (
                  <Empty title="All caught up">
                    Scheduled follow-ups will appear here.
                  </Empty>
                )}
              </section>
            </div>
          )}
          <div className="chart-grid">
            <Breakdown
              title="Opportunities by category"
              values={data.by_category}
            />
            <Breakdown title="Where you’re looking" values={data.by_location} />
            <Breakdown title="Jobs by primary source" values={data.by_source} />
            <Breakdown
              title="Specified-work assessment"
              values={data.by_specified_work}
            />
          </div>
          {!analyticsOnly && (
            <div className="evidence-note">
              <span className="note-icon">i</span>
              <div>
                <strong>Regional doesn’t automatically mean eligible.</strong>
                <p>
                  Verify duties, postcode and visa subclass before relying on
                  specified work. Every assessment has its own evidence.
                </p>
              </div>
              <Link href="/jobs?specified_work_status=Unclear%20%2F%20requires%20verification">
                Review unclear jobs <ArrowRight size={16} />
              </Link>
            </div>
          )}
        </>
      )}
    </>
  );
}
