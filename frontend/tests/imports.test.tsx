import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { ImportReview } from "@/components/import-review";
import { ImportWorkspace } from "@/components/import-workspace";
import { api, patch, post } from "@/lib/api";
import type { ImportItem } from "@/lib/import-types";

vi.mock("@/lib/api", () => ({ api: vi.fn(), patch: vi.fn(), post: vi.fn() }));
const item: ImportItem = {
  id: "i1",
  position: 0,
  revision: 1,
  status: "pending",
  job_id: null,
  original: "Original text",
  extracted: {
    title: "Cellar Hand",
    company: "Demo",
    location: "Barossa",
    state: "SA",
  },
  warnings: [],
  errors: [],
  missing: ["postcode"],
  matches: [],
  batch_matches: [],
  normalized_title: "cellar hand",
  normalized_company: "demo",
};
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api).mockResolvedValue([]);
});

it("requires explicit duplicate acknowledgement before importing or attaching", async () => {
  const duplicate = {
    ...item,
    matches: [
      {
        id: "j1",
        title: "Cellar Hand",
        company: "Demo",
        status: "Rejected",
        reasons: ["Same company and title"],
        flags: ["Previously rejected"],
      },
    ],
  };
  vi.mocked(post).mockResolvedValue({ id: "b1", items: [] });
  render(<ImportReview item={duplicate} batchId="b1" onSaved={vi.fn()} />);
  expect(
    screen.getByRole("button", { name: "Attach to existing job" }),
  ).toBeDisabled();
  expect(screen.getByText("Previously rejected")).toBeVisible();
  fireEvent.click(screen.getByRole("checkbox", { name: /I reviewed/ }));
  fireEvent.click(
    screen.getByRole("button", { name: "Attach to existing job" }),
  );
  await waitFor(() =>
    expect(post).toHaveBeenCalledWith("/imports/b1/approve", {
      decisions: [
        expect.objectContaining({
          action: "attach",
          target_job_id: "j1",
          acknowledge_warnings: true,
        }),
      ],
    }),
  );
});

it("requires corrections to be saved and leaves original text unchanged", async () => {
  vi.mocked(patch).mockResolvedValue({ id: "b1", items: [] });
  render(<ImportReview item={item} batchId="b1" onSaved={vi.fn()} />);
  fireEvent.change(screen.getByLabelText("title", { exact: true }), {
    target: { value: "Updated title" },
  });
  expect(
    screen.getByRole("button", { name: "Approve and import" }),
  ).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Save corrections" }));
  await waitFor(() =>
    expect(patch).toHaveBeenCalledWith("/imports/b1/i1", {
      revision: 1,
      fields: expect.objectContaining({ title: "Updated title" }),
    }),
  );
  expect(screen.getByText("Original text")).toBeInTheDocument();
});

it("shows staging errors and does not claim an import succeeded", async () => {
  vi.mocked(post).mockRejectedValue(new Error("CSV needs unique column names"));
  render(<ImportWorkspace />);
  fireEvent.change(screen.getByLabelText("Advertisements or export"), {
    target: { value: "title,title\nx,y" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Extract for review" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "CSV needs unique column names",
  );
  expect(
    screen.queryByRole("button", { name: /Import selected/ }),
  ).not.toBeInTheDocument();
});

it("blocks invalid eligibility from approval", () => {
  render(
    <ImportReview
      item={{
        ...item,
        errors: [
          {
            field: "eligibility",
            message: "Eligible assessments need an evidence source",
          },
        ],
      }}
      batchId="b1"
      onSaved={vi.fn()}
    />,
  );
  expect(
    screen.getByRole("button", { name: "Approve and import" }),
  ).toBeDisabled();
  expect(
    screen.getByText(/Eligible assessments need an evidence source/),
  ).toBeVisible();
});

it("keeps the current batch resumable when recent-list responses arrive late", async () => {
  type Recent = { id: string; format: string; created_at: string }[];
  let finishInitial!: (value: Recent) => void;
  let finishRefresh!: (value: Recent) => void;
  const initial = new Promise<Recent>((resolve) => {
    finishInitial = resolve;
  });
  const refresh = new Promise<Recent>((resolve) => {
    finishRefresh = resolve;
  });
  vi.mocked(api)
    .mockImplementationOnce(() => initial)
    .mockImplementationOnce(() => refresh);
  vi.mocked(post).mockResolvedValue({
    id: "stable-current-batch",
    items: [item],
  });
  render(<ImportWorkspace />);
  fireEvent.change(screen.getByLabelText("Advertisements or export"), {
    target: {
      value: "Title: Cellar Hand\nCompany: Demo\nLocation: Barossa\nState: SA",
    },
  });
  fireEvent.click(screen.getByRole("button", { name: "Extract for review" }));
  await screen.findByRole("heading", { name: "1 awaiting review" });
  const resume = screen.getByLabelText("Resume a saved batch");
  expect(resume).toHaveValue("stable-current-batch");
  expect(resume).toBeDisabled();
  await act(async () => {
    finishRefresh([]);
  });
  await waitFor(() => expect(resume).toBeEnabled());
  await act(async () => {
    finishInitial([
      { id: "old-batch", format: "text", created_at: "2026-01-01T00:00:00Z" },
    ]);
  });
  expect(resume).toHaveValue("stable-current-batch");
  expect(screen.getByRole("option", { name: /Current batch/ })).toHaveValue(
    "stable-current-batch",
  );
  expect(
    screen.getByRole("heading", { name: "1 awaiting review" }),
  ).toBeVisible();
});
