"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api, dateLabel, post } from "@/lib/api";
import type { ActivityPage } from "@/lib/evidence-types";
import type { JobPage } from "@/lib/types";
import { EvidenceReview } from "./evidence-review";
import { GmailConnection } from "./gmail-connection";
import { EvidenceImport } from "./evidence-import";
import { ErrorMessage, PageHeader } from "./ui";
import { Field } from "./fields";

export function ActivityInbox() {
  const [data, setData] = useState<ActivityPage | null>(null);
  const [filter, setFilter] = useState("pending");
  const [provider, setProvider] = useState("");
  const [direction, setDirection] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [approving, setApproving] = useState(false);
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [followups, setFollowups] = useState<JobPage | null>(null);
  const [recommendations, setRecommendations] = useState<{
    items: { id: string; created_at: string; pending: number }[];
  } | null>(null);
  const load = useCallback(() => {
    const query = new URLSearchParams({ page: String(page) });
    if (filter) query.set("review_status", filter);
    if (provider) query.set("provider", provider);
    if (direction) query.set("direction", direction);
    return api<ActivityPage>(`/activity?${query}`);
  }, [filter, page, provider, direction]);
  function refresh() {
    void load()
      .then((result) => {
        setData(result);
        setError("");
        setSelected([]);
      })
      .catch((e) => setError(e.message));
  }
  useEffect(() => {
    let active = true;
    load()
      .then((result) => {
        if (active) {
          setData(result);
          setError("");
        }
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [load]);
  useEffect(() => {
    api<JobPage>("/jobs?attention=Follow-up%20this%20week")
      .then(setFollowups)
      .catch((e) => setError(e.message));
    api<NonNullable<typeof recommendations>>("/activity/recommendations")
      .then(setRecommendations)
      .catch((e) => setError(e.message));
  }, []);
  const batch =
    data?.items.filter(
      (event) => event.batch_approvable && selected.includes(event.id),
    ) ?? [];
  return (
    <>
      <PageHeader
        title="Activity Inbox"
        description="Review external evidence, confirm the match, then approve changes to your application record."
      />
      <GmailConnection onSynced={refresh} />
      <EvidenceImport onImported={refresh} />
      <section className="panel">
        <h2>Daily review</h2>
        <p>
          External sources are proposals. They never change your application
          status until you approve.
        </p>
        <div className="form-grid">
          <Field label="Review queue">
            <select
              value={filter}
              onChange={(e) => {
                setFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="pending">Needs review</option>
              <option value="needs_match">Needs matching</option>
              <option value="needs_review">Uncertain evidence</option>
              <option value="approved">Approved</option>
              <option value="dismissed">Dismissed</option>
              <option value="">All activity</option>
            </select>
          </Field>
          <Field label="Evidence provider">
            <select
              value={provider}
              onChange={(e) => {
                setProvider(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All providers</option>
              {[
                "gmail",
                "seek",
                "indeed",
                "backpacker_jobboard",
                "company_site",
                "chatgpt",
                "manual",
              ].map((value) => (
                <option key={value}>{value}</option>
              ))}
            </select>
          </Field>
          <Field label="Activity type">
            <select
              value={direction}
              onChange={(e) => {
                setDirection(e.target.value);
                setPage(1);
                setSelected([]);
              }}
            >
              <option value="">All activity</option>
              <option value="outgoing">Applications detected</option>
              <option value="incoming">Employer updates</option>
              <option value="platform">Platform updates</option>
            </select>
          </Field>
        </div>
        <p>
          <Link href="/imports">
            Review job recommendations and advertisement drafts →
          </Link>
        </p>
      </section>
      {error && <ErrorMessage message={error} />}
      {!data && !error && <p role="status">Loading evidence…</p>}
      {data && (
        <>
          <p>{data.total} evidence records in this queue</p>
          {batch.length > 0 && (
            <button
              className="button primary"
              disabled={approving}
              onClick={async () => {
                setApproving(true);
                setError("");
                try {
                  await post("/activity/approve-batch", {
                    decisions: Object.fromEntries(
                      batch.map((event) => [
                        event.id,
                        {
                          revision: event.revision,
                          status: event.proposed_status,
                          fields: event.proposed_fields,
                          review_actor: "user",
                        },
                      ]),
                    ),
                  });
                  refresh();
                } catch (e) {
                  setError((e as Error).message);
                } finally {
                  setApproving(false);
                }
              }}
            >
              Approve {batch.length} selected displayed changes
            </button>
          )}
          {!data.items.length && <p>No evidence awaiting this review.</p>}
          {data.items.map((event) => (
            <div key={`${event.id}:${event.revision}`}>
              {event.batch_approvable && (
                <label className="import-check">
                  <input
                    type="checkbox"
                    checked={selected.includes(event.id)}
                    onChange={(e) =>
                      setSelected(
                        e.target.checked
                          ? [...selected, event.id]
                          : selected.filter((id) => id !== event.id),
                      )
                    }
                  />
                  Select displayed {event.proposed_status} proposal for{" "}
                  {event.job?.title} — {event.job?.company}
                </label>
              )}
              <EvidenceReview event={event} onSaved={refresh} />
            </div>
          ))}
          <div className="detail-chips">
            <button
              className="button"
              disabled={page === 1}
              onClick={() => setPage(page - 1)}
            >
              Previous
            </button>
            <span>Page {page}</span>
            <button
              className="button"
              disabled={page * data.page_size >= data.total}
              onClick={() => setPage(page + 1)}
            >
              Next
            </button>
          </div>
        </>
      )}
      <section className="panel">
        <h2>Recommendations</h2>
        {recommendations?.items.map((batch) => (
          <p key={batch.id}>
            <Link href={`/imports?batch=${batch.id}`}>
              ChatGPT Daily Search · {batch.pending} drafts awaiting review
            </Link>{" "}
            · {dateLabel(batch.created_at)}
          </p>
        ))}
        {recommendations?.items.length === 0 && (
          <p>No recommendation drafts awaiting review.</p>
        )}
        <Link href="/imports">Import recommendation JSON →</Link>
      </section>
      <section className="panel">
        <h2>Upcoming follow-ups</h2>
        {followups?.items.map((job) => (
          <p key={job.id}>
            <Link href={`/jobs/${job.id}`}>
              {job.title} — {job.company}
            </Link>{" "}
            · {dateLabel(job.application.follow_up_date)}
          </p>
        ))}
        {followups?.total === 0 && <p>No follow-ups this week.</p>}
      </section>
    </>
  );
}
