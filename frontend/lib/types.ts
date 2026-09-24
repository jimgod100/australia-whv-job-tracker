export const statuses = [
  "Not reviewed",
  "Interested",
  "Preparing",
  "Applied",
  "Follow-up",
  "Interview",
  "Rejected",
  "Withdrawn",
  "Offer",
  "Accepted",
  "Expired",
] as const;
export const eligibility = [
  "Confirmed eligible",
  "Likely eligible",
  "Unclear / requires verification",
  "Not eligible",
] as const;
export const suitability = [
  "Excellent",
  "Good",
  "Possible",
  "Poor",
  "Unknown",
] as const;
export const priorities = ["High", "Medium", "Low"] as const;
export const categories = [
  "Winery / Vintage",
  "Cellar Operator",
  "Packaging",
  "Food production",
  "Poultry processing",
  "Agricultural packing",
  "Farm work",
  "Community stores",
  "Roadhouse / hospitality",
  "Hotel / housekeeping",
  "Factory / production",
  "Software / Cloud",
  "Other",
];
export const regions = [
  "Adelaide",
  "Barossa Valley",
  "McLaren Vale",
  "Riverland",
  "Outback SA",
  "Other",
];
export type ApplicationStatus = (typeof statuses)[number];
export type Application = {
  id: string;
  job_id: string;
  status: ApplicationStatus;
  applied_at: string | null;
  application_method: string | null;
  resume_version: string | null;
  cover_letter_version: string | null;
  follow_up_date: string | null;
  response_date: string | null;
  rejection_date: string | null;
  interview_date: string | null;
  offer_date: string | null;
  notes: string;
  updated_at?: string;
  history: {
    id: string;
    status: string;
    created_at: string;
    changes: Record<string, unknown>;
  }[];
};
export type Job = {
  attention?: string[];
  id: string;
  title: string;
  company: string;
  location: string;
  suburb: string | null;
  state: string;
  postcode: string | null;
  region: string;
  country: string;
  source: string;
  source_url: string | null;
  external_job_id: string | null;
  employment_type: string | null;
  category: string;
  salary_text: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_period: string | null;
  description: string;
  raw_advertisement: string;
  date_posted: string | null;
  date_discovered: string;
  closing_date: string | null;
  start_date: string | null;
  accommodation_available: boolean | null;
  transport_required: boolean | null;
  own_vehicle_required: boolean | null;
  drivers_licence_required: boolean | null;
  whv_accepted: boolean | null;
  whv_evidence: string;
  visa_subclass: string;
  specified_work_status: (typeof eligibility)[number];
  specified_work_reason: string;
  specified_work_source: string;
  assessed_at: string | null;
  march_2027_suitability: (typeof suitability)[number];
  march_2027_reason: string;
  priority: (typeof priorities)[number];
  notes: string;
  is_demo: boolean;
  archived: boolean;
  merged_into_id: string | null;
  created_at: string;
  updated_at: string;
  application: Application;
  sources: {
    id: string;
    source: string;
    url: string | null;
    raw_text: string;
    captured_at: string;
  }[];
  duplicates?: Duplicate[];
  merged_records?: Job[];
};
export type Duplicate = {
  id: string;
  job_id: string;
  candidate_id: string;
  reasons: string[];
  resolution: string;
};
export type JobPage = {
  items: Job[];
  total: number;
  page: number;
  page_size: number;
};
export type Summary = {
  total: number;
  new: number;
  interested: number;
  applied: number;
  interviews: number;
  rejections: number;
  offers: number;
  applications_this_week: number;
  response_rate: number;
  response_numerator: number;
  response_denominator: number;
  statuses: Record<string, number>;
  by_category: Record<string, number>;
  by_location: Record<string, number>;
  by_source: Record<string, number>;
  by_specified_work: Record<string, number>;
  recent_jobs: Job[];
  follow_ups: Job[];
};
export type Company = {
  id: string;
  name: string;
  website: string | null;
  careers_url: string | null;
  industry: string | null;
  location: string | null;
  notes: string;
};
export type DocumentVersion = {
  id: string;
  kind: string;
  name: string;
  filename: string;
  notes: string;
};
