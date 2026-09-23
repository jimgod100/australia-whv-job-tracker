import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApplicationEditor } from "@/components/application-editor";
import { DuplicateReview } from "@/components/duplicate-review";
import { JobForm } from "@/components/job-form";
import { api, patch, post } from "@/lib/api";
import { statusTone } from "@/components/ui";
import type { Application } from "@/lib/types";

vi.mock("@/lib/api", async (original) => ({
  ...(await original<typeof import("@/lib/api")>()),
  patch: vi.fn(),
  post: vi.fn(),
  api: vi.fn(),
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
const application: Application = {
  id: "a1",
  job_id: "j1",
  status: "Interested",
  applied_at: null,
  application_method: null,
  resume_version: null,
  cover_letter_version: null,
  follow_up_date: null,
  response_date: null,
  rejection_date: null,
  interview_date: null,
  offer_date: null,
  notes: "",
  history: [],
};
beforeEach(() => vi.clearAllMocks());

describe("Application workflow", () => {
  it("submits status, document versions and follow-up date together", async () => {
    const saved = { ...application, status: "Applied" as const };
    vi.mocked(patch).mockResolvedValue(saved);
    const onSaved = vi.fn();
    render(
      <ApplicationEditor
        application={application}
        documents={[]}
        onSaved={onSaved}
      />,
    );
    fireEvent.change(screen.getByLabelText("Application status"), {
      target: { value: "Applied" },
    });
    fireEvent.change(screen.getByLabelText("CV version used"), {
      target: { value: "Winery v2" },
    });
    fireEvent.change(screen.getByLabelText("Follow-up date"), {
      target: { value: "2027-03-12" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save application" }));
    await waitFor(() =>
      expect(patch).toHaveBeenCalledWith(
        "/applications/a1",
        expect.objectContaining({
          status: "Applied",
          resume_version: "Winery v2",
          follow_up_date: "2027-03-12",
        }),
      ),
    );
    expect(onSaved).toHaveBeenCalledWith(saved);
    expect(screen.getByRole("status")).toHaveTextContent("Application saved");
  });
  it("surfaces server failures without claiming success", async () => {
    vi.mocked(patch).mockRejectedValue(new Error("Database unavailable"));
    render(
      <ApplicationEditor
        application={application}
        documents={[]}
        onSaved={vi.fn()}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Save application" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Database unavailable",
    );
    expect(screen.queryByText("Application saved")).not.toBeInTheDocument();
  });
});

it("requires a concrete merge confirmation before mutating", async () => {
  vi.mocked(post).mockResolvedValue({});
  const onChanged = vi.fn();
  render(
    <DuplicateReview
      jobId="j1"
      duplicates={[
        {
          id: "d1",
          job_id: "j1",
          candidate_id: "j2",
          reasons: ["Same canonical source URL"],
          resolution: "pending",
        },
      ]}
      onChanged={onChanged}
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: "Merge into this job" }));
  expect(post).not.toHaveBeenCalled();
  fireEvent.click(
    screen.getByRole("button", { name: "Confirm merge into this job" }),
  );
  await waitFor(() =>
    expect(post).toHaveBeenCalledWith("/duplicates/d1/merge", {
      keep_job_id: "j1",
    }),
  );
  expect(onChanged).toHaveBeenCalled();
});

it("defaults imported jobs to unknown WHV and unclear eligibility", () => {
  render(<JobForm />);
  expect(screen.getByLabelText("Accepts Working Holiday Visa")).toHaveValue("");
  expect(screen.getByLabelText("Assessment status")).toHaveValue(
    "Unclear / requires verification",
  );
  expect(screen.getByLabelText("Start-date fit")).toHaveValue("Unknown");
  expect(api).not.toHaveBeenCalled();
});

it("does not color an unclear assessment as eligible", () => {
  expect(statusTone("Unclear / requires verification")).toBe("neutral");
  expect(statusTone("Likely eligible")).toBe("amber");
  expect(statusTone("Confirmed eligible")).toBe("green");
});
