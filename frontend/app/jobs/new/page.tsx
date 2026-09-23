import { JobForm } from "@/components/job-form";
import { PageHeader } from "@/components/ui";
export default function NewJob() {
  return (
    <>
      <PageHeader
        eyebrow="BUILD YOUR SHORTLIST"
        title="Add an opportunity"
        description="Save the advertisement first. Review suitability when you have the evidence."
      />
      <JobForm />
    </>
  );
}
