import { Badge } from "@/components/ui";
import { providerLabels, type HistoricalSummary } from "@/lib/sync-types";

export function SyncReport({ summary }: { summary: HistoricalSummary }) {
  return (
    <section className="panel">
      <h2>Historical reconciliation</h2>
      <p className="muted">
        Latest historical run for each provider. Identified applications count
        distinct matched Jobs across sources; unmatched evidence may describe
        additional applications.
      </p>
      <p>
        {summary.unique_applications} identified applications ·{" "}
        {summary.matched_existing_jobs} matched existing Jobs ·{" "}
        {summary.jobs_created} Jobs created · {summary.needs_review} need review
        · {summary.needs_match} need a match
      </p>
      {summary.providers.length === 0 ? (
        <p>No historical backfill requested yet.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Provider / scope</th>
                <th>Run</th>
                <th>Evidence</th>
                <th>Approved</th>
                <th>Linked</th>
                <th>Review / match</th>
                <th>Duplicates</th>
              </tr>
            </thead>
            <tbody>
              {summary.providers.map((report) => (
                <tr key={report.run.id}>
                  <td>
                    {providerLabels[report.provider]}
                    <small>
                      {report.run.since
                        ? `Since ${report.run.since}`
                        : "Accessible platform history"}
                    </small>
                  </td>
                  <td>
                    <Badge>{report.run.status}</Badge>
                    {report.limit_reached && (
                      <p>Limit reached; coverage is partial.</p>
                    )}
                  </td>
                  <td>{report.unique_evidence}</td>
                  <td>{report.auto_approved}</td>
                  <td>{report.lifecycle_linked}</td>
                  <td>
                    {report.needs_review} / {report.needs_match}
                  </td>
                  <td>{report.duplicates_skipped}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="muted">
        Only collected evidence is counted. Providers may omit deleted or
        inaccessible historical records.
      </p>
    </section>
  );
}
