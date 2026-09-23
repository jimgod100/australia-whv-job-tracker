"use client";
import { categories, priorities, regions, type Job } from "@/lib/types";
import { Field, OptionalBoolean, SelectField, TextField } from "./fields";

export function JobInformationFields({ job }: { job?: Job }) {
  return (
    <section className="panel">
      <h2>Job information</h2>
      <div className="form-grid">
        <TextField
          label="Job title *"
          name="title"
          required
          maxLength={250}
          defaultValue={job?.title}
        />
        <TextField
          label="Company *"
          name="company"
          required
          maxLength={200}
          defaultValue={job?.company}
        />
        <TextField
          label="Location *"
          name="location"
          required
          maxLength={200}
          defaultValue={job?.location}
        />
        <SelectField
          label="Region"
          name="region"
          options={[
            ...regions,
            ...(job?.region && !regions.includes(job.region)
              ? [job.region]
              : []),
          ]}
          defaultValue={job?.region || "Adelaide"}
        />
        <TextField
          label="Suburb"
          name="suburb"
          defaultValue={job?.suburb ?? ""}
        />
        <TextField
          label="Postcode"
          name="postcode"
          pattern="[0-9]{4}"
          maxLength={4}
          defaultValue={job?.postcode ?? ""}
        />
        <SelectField
          label="State"
          name="state"
          options={["SA", "WA", "NT", "QLD", "NSW", "VIC", "TAS", "ACT"]}
          defaultValue={job?.state ?? "SA"}
        />
        <SelectField
          label="Category"
          name="category"
          options={[
            ...categories,
            ...(job?.category && !categories.includes(job.category)
              ? [job.category]
              : []),
          ]}
          defaultValue={job?.category ?? "Other"}
        />
        <TextField
          label="Employment type"
          name="employment_type"
          placeholder="Casual, seasonal, full-time…"
          defaultValue={job?.employment_type ?? ""}
        />
        <TextField
          label="Salary as advertised"
          name="salary_text"
          placeholder="AUD $30–34 / hour"
          defaultValue={job?.salary_text ?? ""}
        />
        <TextField
          label="Minimum salary (AUD)"
          name="salary_min"
          type="number"
          min="0"
          step="0.01"
          defaultValue={job?.salary_min ?? ""}
        />
        <TextField
          label="Maximum salary (AUD)"
          name="salary_max"
          type="number"
          min="0"
          step="0.01"
          defaultValue={job?.salary_max ?? ""}
        />
        <SelectField
          label="Salary period"
          name="salary_period"
          options={["", "hour", "day", "week", "year"]}
          defaultValue={job?.salary_period ?? ""}
        />
        <SelectField
          label="Priority"
          name="priority"
          options={priorities}
          defaultValue={job?.priority ?? "Medium"}
        />
        <TextField
          label="Date posted"
          name="date_posted"
          type="date"
          defaultValue={job?.date_posted ?? ""}
        />
        <TextField
          label="Closing date"
          name="closing_date"
          type="date"
          defaultValue={job?.closing_date ?? ""}
        />
        <TextField
          label="Advertised start date"
          name="start_date"
          type="date"
          defaultValue={job?.start_date ?? ""}
        />
        <TextField
          label="Date discovered"
          name="date_discovered"
          type="date"
          required
          defaultValue={
            job?.date_discovered ?? new Date().toLocaleDateString("en-CA")
          }
        />
      </div>
      <Field label="Description">
        <textarea
          name="description"
          rows={5}
          maxLength={100000}
          defaultValue={job?.description}
        />
      </Field>
      <div className="form-grid">
        <OptionalBoolean
          label="Accommodation available"
          name="accommodation_available"
          value={job?.accommodation_available}
        />
        <OptionalBoolean
          label="Transport required"
          name="transport_required"
          value={job?.transport_required}
        />
        <OptionalBoolean
          label="Own vehicle required"
          name="own_vehicle_required"
          value={job?.own_vehicle_required}
        />
        <OptionalBoolean
          label="Driver’s licence required"
          name="drivers_licence_required"
          value={job?.drivers_licence_required}
        />
      </div>
    </section>
  );
}
