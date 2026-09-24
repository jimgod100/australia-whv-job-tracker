"use client";
import { useState } from "react";
import Link from "next/link";
import { patch, post } from "@/lib/api";
import type { ImportBatch, ImportItem } from "@/lib/import-types";
import { Field, TextField } from "./fields";
import { ErrorMessage } from "./ui";

const fields = [
  "title",
  "company",
  "location",
  "state",
  "postcode",
  "source",
  "source_url",
  "category",
  "date_posted",
  "start_date",
  "closing_date",
  "region",
];
export function ImportReview({
  item,
  batchId,
  onSaved,
}: {
  item: ImportItem;
  batchId: string;
  onSaved: (batch: ImportBatch) => void;
}) {
  const [draft, setDraft] = useState(item.extracted);
  const [acknowledged, setAcknowledged] = useState(false);
  const [restoreHistory, setRestoreHistory] = useState(false);
  const [target, setTarget] = useState(item.matches[0]?.id ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const dirty = JSON.stringify(draft) !== JSON.stringify(item.extracted);
  const hasWarnings = !!(
    item.warnings.length ||
    item.matches.length ||
    item.batch_matches.length
  );
  async function act(action: "save" | "import" | "attach" | "skip") {
    setBusy(true);
    setError("");
    try {
      const result =
        action === "save"
          ? await patch<ImportBatch>(`/imports/${batchId}/${item.id}`, {
              revision: item.revision,
              fields: draft,
            })
          : await post<ImportBatch>(`/imports/${batchId}/approve`, {
              decisions: [
                {
                  id: item.id,
                  revision: item.revision,
                  action,
                  target_job_id: target || null,
                  acknowledge_warnings: acknowledged,
                  restore_application_history: restoreHistory,
                },
              ],
            });
      onSaved(result);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="panel import-editor" aria-label="Review advertisement">
      <h2>Advertisement {item.position + 1}</h2>
      {error && <ErrorMessage message={error} />}
      <p className="muted">
        Save corrections before approving. Unknown details can stay blank;
        title, company, location and state are required.
      </p>
      <div className="form-grid">
        {fields.map((name) => (
          <TextField
            key={name}
            label={name.replaceAll("_", " ")}
            value={String(draft[name] ?? "")}
            onChange={(e) =>
              setDraft({ ...draft, [name]: e.target.value || null })
            }
          />
        ))}
      </div>
      {Object.keys(draft).some(
        (name) =>
          ![
            ...fields,
            "description",
            "raw_advertisement",
            "notes",
            "priority",
          ].includes(name),
      ) && (
        <details>
          <summary>Other extracted facts</summary>
          <p className="muted">
            Correct imported values here. For yes/no fields use true or false;
            clear a value to leave it unspecified.
          </p>
          <div className="form-grid">
            {Object.keys(draft)
              .filter(
                (name) =>
                  ![
                    ...fields,
                    "description",
                    "raw_advertisement",
                    "notes",
                    "priority",
                  ].includes(name),
              )
              .map((name) => (
                <TextField
                  key={name}
                  label={name.replaceAll("_", " ")}
                  value={String(draft[name] ?? "")}
                  onChange={(e) => {
                    const next = { ...draft };
                    if (e.target.value) next[name] = e.target.value;
                    else delete next[name];
                    setDraft(next);
                  }}
                />
              ))}
          </div>
        </details>
      )}
      <Field label="Priority">
        <select
          value={String(draft.priority ?? "Medium")}
          onChange={(e) => setDraft({ ...draft, priority: e.target.value })}
        >
          {["High", "Medium", "Low"].map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
      </Field>
      <Field label="Description">
        <textarea
          rows={5}
          value={String(draft.description ?? "")}
          onChange={(e) => setDraft({ ...draft, description: e.target.value })}
        />
      </Field>
      <Field label="Review notes">
        <textarea
          rows={2}
          value={String(draft.notes ?? "")}
          onChange={(e) => setDraft({ ...draft, notes: e.target.value })}
        />
      </Field>
      <p className="notice">
        Specified work remains unverified. Record any assessment and its
        evidence on the job detail page after import.
      </p>
      <p className="muted">
        Matching keys: {item.normalized_title || "No title"} ·{" "}
        {item.normalized_company || "No company"}
      </p>
      {item.missing.length > 0 && (
        <p>
          Missing information: {item.missing.join(", ").replaceAll("_", " ")}
        </p>
      )}
      {item.errors.map((e, i) => (
        <p className="error" key={i}>
          {e.field}: {e.message}
        </p>
      ))}
      {item.warnings.map((warning, i) => (
        <p className="notice" key={i}>
          {warning}
        </p>
      ))}
      {item.batch_matches.length > 0 && (
        <p className="notice">
          Possible duplicate of advertisements {item.batch_matches.join(", ")}{" "}
          in this batch.
          {Object.entries(item.batch_matching_reasons ?? {}).map(
            ([position, reasons]) => (
              <span className="cell-meta" key={position}>
                Advertisement {position}: {reasons.join(". ")}
              </span>
            ),
          )}
        </p>
      )}
      {item.matches.map((match) => (
        <div className="notice" key={match.id}>
          <Link href={`/jobs/${match.id}`} target="_blank">
            {match.title} · {match.company} →
          </Link>
          <p>Application: {match.status}</p>
          <p>{match.reasons.join(". ")}</p>
          <p>{match.flags.join(" · ")}</p>
        </div>
      ))}
      <details>
        <summary>Original advertisement (unaltered)</summary>
        <pre className="import-original">{item.original}</pre>
      </details>
      <div className="import-actions">
        <button
          className="button"
          disabled={busy || !dirty}
          onClick={() => act("save")}
        >
          Save corrections
        </button>
        <button
          className="button"
          disabled={busy || dirty}
          onClick={() => act("skip")}
        >
          Skip advertisement
        </button>
      </div>
      {hasWarnings && (
        <label className="import-check">
          <input
            type="checkbox"
            checked={acknowledged}
            onChange={(e) => setAcknowledged(e.target.checked)}
          />{" "}
          I reviewed the warnings and possible duplicates
        </label>
      )}
      {item.exported_application && (
        <label className="import-check">
          <input
            type="checkbox"
            checked={restoreHistory}
            onChange={(e) => setRestoreHistory(e.target.checked)}
          />{" "}
          Restore exported application status (
          {item.exported_application.status ?? "Not reviewed"}), dates and
          history when importing a separate opportunity. Original history is
          retained as an audit snapshot.
        </label>
      )}
      {item.matches.length > 0 && (
        <div className="import-actions">
          <Field label="Attach evidence to">
            <select value={target} onChange={(e) => setTarget(e.target.value)}>
              {item.matches.map((m) => (
                <option value={m.id} key={m.id}>
                  {m.title} · {m.status}
                </option>
              ))}
            </select>
          </Field>
          <button
            className="button"
            disabled={busy || dirty || !acknowledged || !target}
            onClick={() => act("attach")}
          >
            Attach to existing job
          </button>
        </div>
      )}
      <button
        className="button primary"
        disabled={
          busy ||
          dirty ||
          !!item.errors.length ||
          (hasWarnings && !acknowledged)
        }
        onClick={() => act("import")}
      >
        {item.matches.length
          ? "Import as separate opportunity"
          : "Approve and import"}
      </button>
    </section>
  );
}
