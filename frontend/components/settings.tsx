"use client";
import { useEffect, useState } from "react";
import { api, post } from "@/lib/api";
import type { DocumentVersion } from "@/lib/types";
import { Field, SelectField, TextField } from "./fields";
import { Badge, ErrorMessage, ExternalLink, PageHeader } from "./ui";

export function Settings() {
  const [documents, setDocuments] = useState<DocumentVersion[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api<DocumentVersion[]>("/documents")
      .then(setDocuments)
      .catch((e) => setError(e.message));
  }, []);
  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError("");
    try {
      const created = await post<DocumentVersion>(
        "/documents",
        Object.fromEntries(new FormData(form)),
      );
      setDocuments((old) => [created, ...old]);
      form.reset();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PageHeader
        eyebrow="WORKSPACE & DOCUMENTS"
        title="Settings"
        description="Keep a record of the documents you send with each application."
      />
      {error && <ErrorMessage message={error} />}
      <div className="detail-grid">
        <div className="detail-main">
          <section className="panel">
            <h2>Document versions</h2>
            <p className="muted">
              Filename and version metadata only. Files stay on your device.
            </p>
            <form onSubmit={save}>
              <div className="form-grid">
                <SelectField
                  label="Document type"
                  name="kind"
                  options={["Resume", "Cover letter"]}
                />
                <TextField
                  label="Version name *"
                  name="name"
                  required
                  placeholder="Winery v2, Company-specific…"
                />
                <TextField
                  label="Filename *"
                  name="filename"
                  required
                  placeholder="jim-wang-winery-v2.pdf"
                />
              </div>
              <Field label="Version notes">
                <textarea name="notes" rows={2} />
              </Field>
              <button className="button primary" disabled={busy}>
                {busy ? "Saving…" : "Add version"}
              </button>
            </form>
            <div className="document-list">
              {documents.map((d) => (
                <div key={d.id}>
                  <div>
                    <strong>{d.name}</strong>
                    <small>{d.filename}</small>
                    {d.notes && <small>{d.notes}</small>}
                  </div>
                  <Badge>{d.kind}</Badge>
                </div>
              ))}
            </div>
          </section>
        </div>
        <aside className="detail-aside">
          <section className="panel">
            <h2>Your plan</h2>
            <dl className="facts">
              <div>
                <dt>Arrival</dt>
                <dd>March 2027</dd>
              </div>
              <div>
                <dt>Focus</dt>
                <dd>South Australia</dd>
              </div>
              <div>
                <dt>Workspace</dt>
                <dd>Single user</dd>
              </div>
            </dl>
          </section>
          <section className="panel">
            <h2>Assessment references</h2>
            <p className="muted">
              Use the rules for your visa subclass. The tracker does not verify
              legal eligibility.
            </p>
            <div className="reference-links">
              <ExternalLink href="https://immi.homeaffairs.gov.au/what-we-do/whm-program/specified-work-conditions/specified-work-417">
                Specified work · 417
              </ExternalLink>
              <ExternalLink href="https://immi.homeaffairs.gov.au/what-we-do/whm-program/specified-work-conditions/specified-work-462">
                Specified work · 462
              </ExternalLink>
            </div>
          </section>
          <section className="panel">
            <h2>Import & email</h2>
            <p className="muted">
              Manual and copied-advertisement entry are available. Email sync
              and scheduled feeds are not connected.
            </p>
          </section>
        </aside>
      </div>
    </>
  );
}
