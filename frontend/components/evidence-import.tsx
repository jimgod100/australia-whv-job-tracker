"use client";
import { useState } from "react";
import { post } from "@/lib/api";
import { ErrorMessage } from "./ui";
import { Field } from "./fields";

export function EvidenceImport({ onImported }: { onImported: () => void }) {
  const [content, setContent] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <details className="panel">
      <summary>Import visible platform application history</summary>
      <p>
        Use the unpacked browser extension or a structured evidence export.
        Uploading creates proposals only.
      </p>
      <Field label="Evidence JSON file">
        <input
          type="file"
          accept=".json"
          onChange={async (e) => {
            const file = e.target.files?.[0];
            if (!file) return;
            if (file.size > 700000) {
              setError("Evidence file must be at most 700 KB");
              return;
            }
            setContent(await file.text());
          }}
        />
      </Field>
      <Field label="Evidence JSON">
        <textarea
          value={content}
          onChange={(e) => setContent(e.target.value)}
          maxLength={700000}
          rows={6}
        />
      </Field>
      {error && <ErrorMessage message={error} />}
      {message && <p role="status">{message}</p>}
      <button
        className="button"
        disabled={busy || !content.trim()}
        onClick={async () => {
          setBusy(true);
          setError("");
          try {
            const parsed: unknown = JSON.parse(content);
            const result = await post<{ created: number }>(
              "/activity/import",
              parsed,
            );
            setMessage(
              `${result.created} new evidence proposals imported. Review before approving any changes.`,
            );
            onImported();
          } catch (e) {
            setError(
              e instanceof SyntaxError
                ? "Invalid JSON file"
                : (e as Error).message,
            );
          } finally {
            setBusy(false);
          }
        }}
      >
        Import evidence for review
      </button>
    </details>
  );
}
