"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { patch, post } from "@/lib/api";
import { eligibility, suitability, type Job } from "@/lib/types";
import { Field, OptionalBoolean, SelectField, TextField } from "./fields";
import { ErrorMessage } from "./ui";
import { JobInformationFields } from "./job-information-fields";

const booleanFields = new Set([
  "whv_accepted",
  "accommodation_available",
  "transport_required",
  "own_vehicle_required",
  "drivers_licence_required",
]);
const nullableFields = new Set([
  "source_url",
  "external_job_id",
  "suburb",
  "postcode",
  "salary_min",
  "salary_max",
  "salary_period",
  "salary_text",
  "employment_type",
  "date_posted",
  "closing_date",
  "start_date",
  "assessed_at",
]);

export function JobForm({
  job,
  onSaved,
}: {
  job?: Job;
  onSaved?: (job: Job) => void;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const payload: Record<string, unknown> = {};
    new FormData(event.currentTarget).forEach((value, key) => {
      const text = String(value).trim();
      payload[key] = booleanFields.has(key)
        ? text === ""
          ? null
          : text === "true"
        : nullableFields.has(key) && text === ""
          ? null
          : ["salary_min", "salary_max"].includes(key)
            ? Number(text)
            : text;
    });
    try {
      const saved = job
        ? await patch<Job>(`/jobs/${job.id}`, payload)
        : await post<Job>("/jobs", payload);
      if (onSaved) onSaved(saved);
      else router.push(`/jobs/${saved.id}`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={save} className="editor-form">
      {error && <ErrorMessage message={error} />}
      <JobInformationFields job={job} />
      <section className="panel">
        <h2>WHV suitability</h2>
        <div className="form-grid">
          <OptionalBoolean
            label="Accepts Working Holiday Visa"
            name="whv_accepted"
            value={job?.whv_accepted}
          />
          <SelectField
            label="Visa subclass assessed"
            name="visa_subclass"
            options={["Unknown", "417", "462"]}
            defaultValue={job?.visa_subclass ?? "Unknown"}
          />
        </div>
        <Field
          label="WHV evidence"
          hint="Required for either Yes or No. Quote the advertisement or employer response."
        >
          <textarea
            name="whv_evidence"
            rows={2}
            defaultValue={job?.whv_evidence}
          />
        </Field>
      </section>
      <section className="panel">
        <h2>Specified work assessment</h2>
        <p className="muted">
          Regional location alone does not establish eligibility. Assess the
          duties, postcode and rules for your visa subclass.
        </p>
        <div className="form-grid">
          <SelectField
            label="Assessment status"
            name="specified_work_status"
            options={eligibility}
            defaultValue={
              job?.specified_work_status ?? "Unclear / requires verification"
            }
          />
          <TextField
            label="Assessment date"
            name="assessed_at"
            type="date"
            defaultValue={job?.assessed_at ?? ""}
          />
        </div>
        <Field label="Assessment reason *">
          <textarea
            name="specified_work_reason"
            required
            rows={3}
            defaultValue={
              job?.specified_work_reason ??
              "Duties, visa subclass and postcode need verification."
            }
          />
        </Field>
        <Field
          label="Evidence / source"
          hint="Required for Likely or Confirmed. Confirmation also needs visa subclass, postcode and assessment date."
        >
          <textarea
            name="specified_work_source"
            rows={3}
            placeholder="Official rules URL, relevant duties, employer confirmation…"
            defaultValue={job?.specified_work_source}
          />
        </Field>
      </section>
      <section className="panel">
        <h2>March 2027 suitability</h2>
        <SelectField
          label="Start-date fit"
          name="march_2027_suitability"
          options={suitability}
          defaultValue={job?.march_2027_suitability ?? "Unknown"}
        />
        <Field
          label="Suitability reason *"
          hint="Consider start dates, recruitment period, season, closing date, immediate-start wording and duration."
        >
          <textarea
            name="march_2027_reason"
            required
            rows={3}
            defaultValue={
              job?.march_2027_reason ?? "No verified commencement information."
            }
          />
        </Field>
      </section>
      <section className="panel">
        <h2>Sources / original advertisement</h2>
        <p className="muted">
          Paste a URL and the advertisement text. Nothing is scraped or fetched
          from the source website.
        </p>
        <div className="form-grid">
          <SelectField
            label="Source"
            name="source"
            options={[
              "manual",
              "SEEK",
              "Indeed",
              "Jora",
              "Facebook",
              "company career page",
              "email",
              "referral",
              ...(job &&
              ![
                "manual",
                "SEEK",
                "Indeed",
                "Jora",
                "Facebook",
                "company career page",
                "email",
                "referral",
              ].includes(job.source)
                ? [job.source]
                : []),
            ]}
            defaultValue={job?.source ?? "manual"}
          />
          <TextField
            label="External job ID"
            name="external_job_id"
            defaultValue={job?.external_job_id ?? ""}
          />
        </div>
        <TextField
          label="Job URL"
          name="source_url"
          type="url"
          placeholder="https://…"
          defaultValue={job?.source_url ?? ""}
        />
        <Field label="Copied original advertisement">
          <textarea
            name="raw_advertisement"
            rows={5}
            maxLength={100000}
            defaultValue={job?.raw_advertisement}
          />
        </Field>
      </section>
      <section className="panel">
        <h2>Notes</h2>
        <Field label="Personal notes">
          <textarea
            name="notes"
            rows={4}
            maxLength={50000}
            defaultValue={job?.notes}
          />
        </Field>
      </section>
      <div className="form-actions">
        <Link className="button" href={job ? `/jobs/${job.id}` : "/jobs"}>
          Cancel
        </Link>
        <button disabled={busy} className="button primary" type="submit">
          {busy ? "Saving…" : job ? "Save changes" : "Save job"}
        </button>
      </div>
    </form>
  );
}
