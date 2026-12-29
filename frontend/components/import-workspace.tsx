"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, post } from "@/lib/api";
import type { ImportBatch } from "@/lib/import-types";
import { Field } from "./fields";
import { Badge, ErrorMessage, PageHeader } from "./ui";
import { ImportReview } from "./import-review";

export function ImportWorkspace() {
  const [format, setFormat] = useState("text");
  const [content, setContent] = useState("");
  const [batch, setBatch] = useState<ImportBatch | null>(null);
  const [recent, setRecent] = useState<
    { id: string; format: string; created_at: string }[]
  >([]);
  const [recentPage, setRecentPage] = useState(1);
  const [hasMore, setHasMore] = useState(true);
  const [selected, setSelected] = useState("");
  const [checked, setChecked] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api<typeof recent>("/imports")
      .then(setRecent)
      .catch((e) => setError(e.message));
    const batchId = new URLSearchParams(window.location.search).get("batch");
    if (batchId && /^[a-zA-Z0-9-]{1,36}$/.test(batchId)) {
      api<ImportBatch>(`/imports/${batchId}`)
        .then((result) => {
          setBatch(result);
          setSelected(
            result.items.find((item) => item.status === "pending")?.id ?? "",
          );
        })
        .catch((e) => setError(e.message));
    }
  }, []);
  function accept(result: ImportBatch) {
    setBatch(result);
    setChecked([]);
    setSelected(
      (current) =>
        result.items.find((i) => i.id === current && i.status === "pending")
          ?.id ??
        result.items.find((i) => i.status === "pending")?.id ??
        "",
    );
  }
  async function run(task: () => Promise<ImportBatch>) {
    setError("");
    setBusy(true);
    try {
      accept(await task());
      const latest = await api<typeof recent>("/imports");
      setRecent((old) => [
        ...latest,
        ...old.filter((b) => !latest.some((n) => n.id === b.id)),
      ]);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const item = batch?.items.find((i) => i.id === selected);
  const ready = (batch?.items ?? []).filter(
    (i) =>
      i.status === "pending" &&
      !i.errors.length &&
      !i.warnings.length &&
      !i.matches.length &&
      !i.batch_matches.length,
  );
  return (
    <>
      <PageHeader
        title="Import & review"
        description="Bring advertisements together, check the facts, then add them to your search."
        action={
          <a
            className="button"
            href="/api/imports/export"
            download="whv-jobs.json"
          >
            Export jobs
          </a>
        }
      />
      {error && <ErrorMessage message={error} />}
      <details className="panel import-input" open={!batch}>
        <summary>Paste or upload new advertisements</summary>
        <section className="import-editor">
          <div className="form-grid">
            <Field label="Input format">
              <select
                value={format}
                onChange={(e) => setFormat(e.target.value)}
              >
                <option value="text">Pasted advertisement(s)</option>
                <option value="url">Job URL</option>
                <option value="csv">CSV file / text</option>
                <option value="json">JSON database export</option>
                <option value="recommendations">
                  ChatGPT Daily Search JSON
                </option>
              </select>
            </Field>
            <Field label="Load a text, CSV or JSON file">
              <input
                type="file"
                accept=".txt,.csv,.json"
                onChange={async (e) => {
                  const file = e.target.files?.[0];
                  if (!file) return;
                  if (file.size > 700000) {
                    setError("Use a file smaller than 700 KB");
                    return;
                  }
                  try {
                    setContent(await file.text());
                    setFormat(
                      file.name.endsWith(".csv")
                        ? "csv"
                        : file.name.endsWith(".json")
                          ? "json"
                          : "text",
                    );
                  } catch {
                    setError("Could not read this file");
                  }
                }}
              />
            </Field>
          </div>
          <Field
            label="Advertisements or export"
            hint="Use labels such as Title:, Company:, Location:, State:, URL:. Separate advertisements with --- on its own line. CSV supports these column names; JSON accepts jobs, items or records arrays."
          >
            <textarea
              rows={7}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder={
                "Title: Vintage Cellar Hand\nCompany: Example Winery (demo)\nLocation: Barossa Valley\nState: SA\n---\nTitle: Packaging Operator"
              }
            />
          </Field>
          <p className="muted">
            URLs are saved without fetching. Free text is preserved; unlabelled
            facts need manual review. Up to 100 advertisements per batch.
          </p>
          <button
            className="button primary"
            disabled={busy || !content.trim()}
            onClick={() =>
              run(() => post<ImportBatch>("/imports", { format, content }))
            }
          >
            {busy ? "Saving…" : "Extract for review"}
          </button>
        </section>
      </details>
      <section className="import-actions">
        {(batch || recent.length > 0) && (
          <Field label="Resume a saved batch">
            <select
              value={batch?.id ?? ""}
              disabled={busy}
              onChange={(e) =>
                e.target.value &&
                run(() => api<ImportBatch>(`/imports/${e.target.value}`))
              }
            >
              <option value="">Choose a batch</option>
              {batch && (
                <option value={batch.id}>
                  Current batch · {batch.id.slice(0, 8)}
                </option>
              )}
              {recent
                .filter((b) => b.id !== batch?.id)
                .map((b) => (
                  <option key={b.id} value={b.id}>
                    {new Date(b.created_at).toLocaleString()} · {b.format} ·{" "}
                    {b.id.slice(0, 8)}
                  </option>
                ))}
            </select>
          </Field>
        )}
        {hasMore && recent.length >= 20 && (
          <button
            className="button"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              setError("");
              try {
                const older = await api<typeof recent>(
                  `/imports?page=${recentPage + 1}`,
                );
                setRecent((old) => [
                  ...old,
                  ...older.filter((b) => !old.some((o) => o.id === b.id)),
                ]);
                setRecentPage((p) => p + 1);
                setHasMore(older.length === 20);
              } catch (e) {
                setError((e as Error).message);
              } finally {
                setBusy(false);
              }
            }}
          >
            Load older batches
          </button>
        )}
      </section>
      {batch && (
        <>
          <div className="import-actions">
            <h2>
              {batch.items.filter((i) => i.status === "pending").length}{" "}
              awaiting review
            </h2>
            <button
              className="button"
              disabled={busy || !ready.length}
              onClick={() => setChecked(ready.map((i) => i.id))}
            >
              Select ready advertisements
            </button>
            <button
              className="button primary"
              disabled={busy || !checked.length}
              onClick={() =>
                run(() =>
                  post<ImportBatch>(`/imports/${batch.id}/approve`, {
                    decisions: checked.map((id) => ({
                      id,
                      revision: batch.items.find((i) => i.id === id)!.revision,
                      action: "import",
                    })),
                  }),
                )
              }
            >
              Import selected ({checked.length})
            </button>
          </div>
          <p className="muted">
            Batch approval is available for complete records without warnings or
            possible duplicates. Review other records individually.
          </p>
          <div className="import-layout">
            <section className="panel import-queue" aria-label="Advertisements">
              {batch.items.map((i) => (
                <div
                  className={`import-row ${selected === i.id ? "selected" : ""}`}
                  key={i.id}
                >
                  {ready.some((r) => r.id === i.id) && (
                    <input
                      aria-label={`Select advertisement ${i.position + 1}`}
                      type="checkbox"
                      checked={checked.includes(i.id)}
                      onChange={(e) =>
                        setChecked((old) =>
                          e.target.checked
                            ? [...old, i.id]
                            : old.filter((id) => id !== i.id),
                        )
                      }
                    />
                  )}
                  <button
                    disabled={busy || i.status !== "pending"}
                    onClick={() => setSelected(i.id)}
                  >
                    <strong>
                      {i.position + 1}.{" "}
                      {String(i.extracted.title ?? "Title needed")}
                    </strong>
                    <small>
                      {String(i.extracted.company ?? "Company needed")}
                    </small>
                    <Badge tone={i.errors.length ? "amber" : "neutral"}>
                      {i.status === "pending"
                        ? `${i.errors.length} issues · ${i.matches.length + i.batch_matches.length} matches`
                        : i.status}
                    </Badge>
                  </button>
                  {i.job_id && (
                    <Link href={`/jobs/${i.job_id}`}>Open job →</Link>
                  )}
                </div>
              ))}
            </section>
            {item && (
              <ImportReview
                key={`${item.id}-${item.revision}`}
                item={item}
                batchId={batch.id}
                onSaved={accept}
              />
            )}
          </div>
        </>
      )}
    </>
  );
}
