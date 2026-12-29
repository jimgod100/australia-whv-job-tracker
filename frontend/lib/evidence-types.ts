import type { Application } from "./types";

export type ExternalEvent = {
  id: string;
  revision: number;
  batch_approvable?: boolean;
  provider: string;
  provider_event_id: string;
  provider_thread_id: string | null;
  source_type: string;
  direction: string;
  source_url: string | null;
  resolved_source_url?: string | null;
  sender: string | null;
  recipients: string[];
  subject: string;
  occurred_at: string | null;
  captured_at: string;
  evidence_excerpt: string;
  proposed_status: Application["status"] | null;
  approved_status?: Application["status"] | null;
  proposed_fields: Record<string, string | null>;
  match_confidence: string;
  match_reasons: string[];
  candidate_job_ids: string[];
  review_status: string;
  reviewed_at: string | null;
  review_actor?:
    "user" | "delegated_agent" | "system" | "legacy_unknown" | null;
  review_note?: string | null;
  automation_rule?: string | null;
  automation_version?: number | null;
  resulting_application_event_id: string | null;
  job: {
    id: string;
    title: string;
    company: string;
    current_status: Application["status"];
  } | null;
};
export function reviewActorLabel(actor: ExternalEvent["review_actor"]): string {
  if (actor === "user") return "User";
  if (actor === "delegated_agent") return "Delegated agent";
  if (actor === "system") return "System automation";
  return "Reviewer unknown (legacy)";
}
export type ActivityPage = {
  items: ExternalEvent[];
  total: number;
  page: number;
  page_size: number;
};
export type EvidenceTimelineData = {
  application: Application;
  discovery: { date: string; source: string };
  sources: {
    id: string;
    source: string;
    captured_at: string;
    url: string | null;
  }[];
  external_events: ExternalEvent[];
};
