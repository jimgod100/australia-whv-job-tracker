"use client";
import { useEffect, useState } from "react";
import { api, post } from "@/lib/api";
import type { Company } from "@/lib/types";
import { Field, TextField } from "./fields";
import { Empty, ErrorMessage, ExternalLink, PageHeader } from "./ui";

export function Companies() {
  const [companies, setCompanies] = useState<Company[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(1);
  useEffect(() => {
    api<Company[]>(`/companies?page=${page}`)
      .then(setCompanies)
      .catch((e) => setError(e.message));
  }, [page]);
  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    const form = event.currentTarget;
    const data = Object.fromEntries(
      [...new FormData(form)].map(([k, v]) => [
        k,
        v || (k === "notes" ? "" : null),
      ]),
    );
    try {
      await post("/companies", data);
      form.reset();
      setCompanies(await api<Company[]>(`/companies?page=${page}`));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PageHeader
        eyebrow="YOUR EMPLOYER DIRECTORY"
        title="Companies"
        description="Keep employer details and career pages close to your shortlist."
      />
      {error && <ErrorMessage message={error} />}
      <details className="panel add-company">
        <summary>Add a company</summary>
        <form onSubmit={save}>
          <div className="form-grid">
            <TextField
              label="Company name *"
              name="name"
              required
              maxLength={200}
            />
            <TextField label="Industry" name="industry" />
            <TextField label="Location" name="location" />
            <TextField label="Website" name="website" type="url" />
            <TextField label="Careers URL" name="careers_url" type="url" />
          </div>
          <Field label="Notes">
            <textarea name="notes" rows={3} />
          </Field>
          <button className="button primary" disabled={busy}>
            Save company
          </button>
        </form>
      </details>
      <div className="company-grid">
        {companies.map((company) => (
          <section className="panel" key={company.id}>
            <div className="company-card-head">
              <span className="company-monogram">
                {company.name.replace("Demo · ", "").slice(0, 2).toUpperCase()}
              </span>
              <h2>{company.name}</h2>
            </div>
            <p className="muted">
              {[company.industry, company.location]
                .filter(Boolean)
                .join(" · ") || "Company details not yet recorded"}
            </p>
            <p className="preserve-lines">{company.notes}</p>
            <div className="row-actions">
              {company.website && (
                <ExternalLink href={company.website}>Website</ExternalLink>
              )}
              {company.careers_url && (
                <ExternalLink href={company.careers_url}>Careers</ExternalLink>
              )}
            </div>
          </section>
        ))}
      </div>
      {companies.length === 0 && (
        <Empty title="No companies yet">
          Companies are also created automatically when you save a job.
        </Empty>
      )}
      <div className="pagination">
        <span>Page {page}</span>
        <div>
          <button
            className="button small"
            disabled={page === 1}
            onClick={() => setPage(page - 1)}
          >
            Previous
          </button>
          <button
            className="button small"
            disabled={companies.length < 50}
            onClick={() => setPage(page + 1)}
          >
            Next
          </button>
        </div>
      </div>
    </>
  );
}
