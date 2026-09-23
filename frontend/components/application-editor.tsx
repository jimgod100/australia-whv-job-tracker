"use client";
import { useState } from "react";
import { dateLabel, patch } from "@/lib/api";
import { statuses, type Application, type DocumentVersion } from "@/lib/types";
import { Field, SelectField, TextField } from "./fields";
import { Badge, ErrorMessage, statusTone } from "./ui";

export function ApplicationEditor({
  application,
  documents,
  onSaved,
}: {
  application: Application;
  documents: DocumentVersion[];
  onSaved: (application: Application) => void;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSaved(false);
    const values = Object.fromEntries(new FormData(event.currentTarget));
    const payload = Object.fromEntries(
      Object.entries(values).map(([k, v]) => [
        k,
        v === "" && k !== "notes" ? null : v,
      ]),
    );
    try {
      onSaved(
        await patch<Application>(`/applications/${application.id}`, payload),
      );
      setSaved(true);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="panel">
      <div className="section-heading">
        <h2>Application</h2>
        <Badge tone={statusTone(application.status)}>
          {application.status}
        </Badge>
      </div>
      <form key={application.updated_at} onSubmit={save}>
        {error && <ErrorMessage message={error} />}
        <div className="form-grid">
          <SelectField
            label="Application status"
            name="status"
            options={statuses}
            defaultValue={application.status}
          />
          <TextField
            label="Application date"
            name="applied_at"
            type="date"
            defaultValue={application.applied_at ?? ""}
          />
          <TextField
            label="Application method"
            name="application_method"
            placeholder="Company portal, email…"
            defaultValue={application.application_method ?? ""}
          />
          <TextField
            label="Follow-up date"
            name="follow_up_date"
            type="date"
            defaultValue={application.follow_up_date ?? ""}
          />
          <TextField
            label="CV version used"
            name="resume_version"
            list="resume-versions"
            defaultValue={application.resume_version ?? ""}
          />
          <TextField
            label="Cover letter version used"
            name="cover_letter_version"
            list="letter-versions"
            defaultValue={application.cover_letter_version ?? ""}
          />
          <TextField
            label="Response date"
            name="response_date"
            type="date"
            defaultValue={application.response_date ?? ""}
          />
          <TextField
            label="Interview date"
            name="interview_date"
            type="date"
            defaultValue={application.interview_date ?? ""}
          />
          <TextField
            label="Rejection date"
            name="rejection_date"
            type="date"
            defaultValue={application.rejection_date ?? ""}
          />
          <TextField
            label="Offer date"
            name="offer_date"
            type="date"
            defaultValue={application.offer_date ?? ""}
          />
        </div>
        <datalist id="resume-versions">
          {documents
            .filter((d) => d.kind === "Resume")
            .map((d) => (
              <option key={d.id} value={`${d.name} · ${d.filename}`} />
            ))}
        </datalist>
        <datalist id="letter-versions">
          {documents
            .filter((d) => d.kind === "Cover letter")
            .map((d) => (
              <option key={d.id} value={`${d.name} · ${d.filename}`} />
            ))}
        </datalist>
        <Field label="Application notes">
          <textarea name="notes" rows={3} defaultValue={application.notes} />
        </Field>
        <p className="muted">
          Changing to Applied records today when no application date is set.
          Interview, rejection and offer dates behave the same way.
        </p>
        <div className="form-actions">
          {saved && (
            <span role="status" className="success">
              Application saved
            </span>
          )}
          <button disabled={busy} className="button primary">
            {busy ? "Saving…" : "Save application"}
          </button>
        </div>
      </form>
      <details className="history">
        <summary>Application history ({application.history.length})</summary>
        {[...application.history].reverse().map((event) => (
          <div className="history-event" key={event.id}>
            <strong>{event.status}</strong>
            <small>{dateLabel(event.created_at)}</small>
            <pre>{JSON.stringify(event.changes, null, 2)}</pre>
          </div>
        ))}
      </details>
    </section>
  );
}
