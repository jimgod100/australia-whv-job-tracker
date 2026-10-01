"use client";
import { useEffect, useState } from "react";
import { api, dateLabel } from "@/lib/api";
import type { EvidenceTimelineData } from "@/lib/evidence-types";
import { reviewActorLabel } from "@/lib/evidence-types";
import { Badge, ErrorMessage, ExternalLink } from "./ui";

export function EvidenceTimeline({ jobId }: { jobId: string }) {
  const [data, setData] = useState<EvidenceTimelineData | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<EvidenceTimelineData>(`/jobs/${jobId}/timeline`)
      .then(setData)
      .catch((e) => setError(e.message));
  }, [jobId]);
  return (
    <section className="panel">
      <h2>Evidence timeline</h2>
      {error && <ErrorMessage message={error} />}
      {data && (
        <>
          <p>
            Canonical application status:{" "}
            <strong>{data.application.status}</strong>
          </p>
          <p>
            Discovered {dateLabel(data.discovery.date)} ·{" "}
            {data.discovery.source}
          </p>
          {data.sources.map((source) => (
            <p key={source.id}>
              Saved {dateLabel(source.captured_at)} · {source.source}{" "}
              {source.url && (
                <ExternalLink href={source.url}>Source</ExternalLink>
              )}
            </p>
          ))}
          {data.external_events.map((event) => (
            <article key={event.id} className="notice">
              <div className="detail-chips">
                <Badge>{event.provider}</Badge>
                <Badge>{event.review_status}</Badge>
              </div>
              <h3>{event.source_type.replaceAll("_", " ")}</h3>
              <p>{event.subject}</p>
              <p>
                Occurred {dateLabel(event.occurred_at)} · Captured{" "}
                {dateLabel(event.captured_at)}
              </p>
              <p>{event.evidence_excerpt}</p>
              <p>Proposal: {event.proposed_status ?? "No status change"}</p>
              {event.approved_status && (
                <p>
                  Approved canonical status at review:{" "}
                  <strong>{event.approved_status}</strong>
                </p>
              )}
              {event.reviewed_at && (
                <p>
                  {event.review_status === "approved"
                    ? reviewActorLabel(event.review_actor)
                    : "Evidence"}{" "}
                  {event.review_status} {dateLabel(event.reviewed_at)}
                </p>
              )}
              {event.review_note && <p>Review note: {event.review_note}</p>}
              <p>Provider event ID: {event.provider_event_id}</p>
              {event.provider_thread_id && (
                <p>Thread ID: {event.provider_thread_id}</p>
              )}
              {event.resulting_application_event_id && (
                <p>
                  Canonical history event:{" "}
                  {event.resulting_application_event_id}
                </p>
              )}
              {event.source_url && (
                <ExternalLink
                  href={event.resolved_source_url ?? event.source_url}
                >
                  Open evidence
                </ExternalLink>
              )}
            </article>
          ))}
          {!data.external_events.length && (
            <p>No external application evidence recorded.</p>
          )}
        </>
      )}
    </section>
  );
}
