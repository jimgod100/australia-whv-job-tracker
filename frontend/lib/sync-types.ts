export type SyncProvider = "gmail" | "seek" | "indeed" | "backpacker_jobboard";
export const providerLabels: Record<SyncProvider, string> = {
  gmail: "Gmail",
  seek: "SEEK",
  indeed: "Indeed",
  backpacker_jobboard: "Backpacker Job Board",
};
export type SyncSource = {
  provider: SyncProvider;
  enabled: boolean;
  auth_status: string;
  collector?: "owned_browser" | "ordinary_chrome";
  collector_last_seen_at?: string | null;
  last_attempt_at: string | null;
  last_success_at: string | null;
  next_run_at: string | null;
  records_seen: number;
  records_created: number;
  records_updated: number;
  consecutive_failures: number;
  requires_reauthentication: boolean;
  last_error_code: string | null;
  last_error_message: string | null;
};
export type SyncRun = {
  id: string;
  provider: SyncProvider;
  kind: string;
  status: string;
  since: string | null;
  created_at: string;
  finished_at: string | null;
  counts: Record<string, number>;
  error_message: string | null;
};
export type RunReport = {
  run: SyncRun;
  provider: SyncProvider;
  unique_evidence: number;
  unique_applications: number;
  matched_existing_jobs: number;
  jobs_created: number;
  auto_approved: number;
  lifecycle_linked: number;
  needs_review: number;
  needs_match: number;
  duplicates_skipped: number;
  limit_reached: boolean;
};
export type HistoricalSummary = {
  providers: RunReport[];
  unique_applications: number;
  matched_existing_jobs: number;
  jobs_created: number;
  needs_review: number;
  needs_match: number;
};
