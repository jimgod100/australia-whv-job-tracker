import { Suspense } from "react";
import { JobList } from "@/components/job-list";
export default function ApplicationsPage() {
  return (
    <Suspense fallback={<p>Loading applications…</p>}>
      <JobList applications />
    </Suspense>
  );
}
