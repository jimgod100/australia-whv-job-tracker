import { Suspense } from "react";
import { JobList } from "@/components/job-list";
export default function JobsPage() {
  return (
    <Suspense fallback={<p>Loading jobs…</p>}>
      <JobList />
    </Suspense>
  );
}
