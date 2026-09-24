export type ImportMatch = {
  id: string;
  title: string;
  company: string;
  status: string;
  reasons: string[];
  flags: string[];
};
export type ImportItem = {
  exported_application?: {
    status?: string;
    applied_at?: string;
    history?: unknown[];
  } | null;
  id: string;
  position: number;
  revision: number;
  status: string;
  job_id: string | null;
  original: string;
  extracted: Record<string, unknown>;
  warnings: string[];
  errors: { field: string; message: string }[];
  missing: string[];
  matches: ImportMatch[];
  batch_matches: number[];
  batch_matching_reasons?: Record<string, string[]>;
  normalized_title: string;
  normalized_company: string;
};
export type ImportBatch = { id: string; items: ImportItem[] };
