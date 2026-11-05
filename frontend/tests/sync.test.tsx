import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { SyncWorkspace } from "@/components/sync-workspace";
import { api, post, patch } from "@/lib/api";

vi.mock("@/lib/api", async (original) => ({
  ...(await original<typeof import("@/lib/api")>()),
  api: vi.fn(),
  post: vi.fn(),
  patch: vi.fn(),
}));
const source = {
  provider: "gmail",
  enabled: true,
  auth_status: "connected",
  last_attempt_at: null,
  last_success_at: null,
  next_run_at: null,
  records_seen: 0,
  records_created: 0,
  records_updated: 0,
  consecutive_failures: 0,
  requires_reauthentication: false,
  last_error_code: null,
  last_error_message: null,
};
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api).mockImplementation(async (path) => {
    if (path === "/sync/sources")
      return {
        items: [
          source,
          {
            ...source,
            provider: "seek",
            auth_status: "expired",
            requires_reauthentication: true,
            last_error_message: "Sign in again.",
          },
        ],
        worker_last_heartbeat: new Date().toISOString(),
      };
    if (path === "/sync/runs") return { items: [] };
    if (path === "/sync/authentication-current") return { status: "none" };
    return {
      providers: [],
      unique_applications: 0,
      matched_existing_jobs: 0,
      jobs_created: 0,
      needs_review: 0,
      needs_match: 0,
    };
  });
  vi.mocked(post).mockResolvedValue({});
  vi.mocked(patch).mockResolvedValue({});
});

it("queues an explicit 180-day bounded historical run", async () => {
  render(<SyncWorkspace />);
  const start = await screen.findByRole("button", {
    name: "Start Gmail backfill",
  });
  fireEvent.click(screen.getByRole("button", { name: "Last 180 days" }));
  fireEvent.click(start);
  await waitFor(() =>
    expect(post).toHaveBeenCalledWith("/sync/sources/gmail/run", {
      since: new Date(Date.now() - 180 * 86400000).toISOString().slice(0, 10),
      max_records: 500,
      historical: true,
    }),
  );
  expect(screen.getByText(/Historical backfill queued/)).toBeInTheDocument();
});

it("surfaces expired authentication and cannot sync until reauthentication", async () => {
  render(<SyncWorkspace />);
  expect(await screen.findByText("Sign in again.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Sync SEEK now" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Connect SEEK" }));
  await waitFor(() =>
    expect(post).toHaveBeenCalledWith("/sync/sources/seek/authenticate", {}),
  );
});

it("provider disable is explicit and retains evidence", async () => {
  render(<SyncWorkspace />);
  fireEvent.click(await screen.findByRole("button", { name: "Disable Gmail" }));
  await waitFor(() =>
    expect(patch).toHaveBeenCalledWith("/sync/sources/gmail", {
      enabled: false,
    }),
  );
  expect(post).not.toHaveBeenCalled();
});

it("ordinary Chrome reauthentication opens normal history and offers explicit collector fallback", async () => {
  const original = vi.mocked(api).getMockImplementation()!;
  vi.mocked(api).mockImplementation(async (path) => {
    if (path === "/sync/sources")
      return {
        items: [
          {
            ...source,
            provider: "seek",
            collector: "ordinary_chrome",
            collector_last_seen_at: null,
          },
        ],
        worker_last_heartbeat: new Date().toISOString(),
      };
    return original(path);
  });
  render(<SyncWorkspace />);
  const history = await screen.findByRole("link", {
    name: "Open SEEK history",
  });
  expect(history).toHaveAttribute(
    "href",
    "https://au.seek.com/my-activity/applied-jobs",
  );
  expect(screen.getByText(/Last Chrome contact: Not yet/)).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "Re-authenticate SEEK" }),
  ).not.toBeInTheDocument();
  fireEvent.click(
    screen.getByRole("button", { name: "Use Docker browser for SEEK" }),
  );
  await waitFor(() =>
    expect(patch).toHaveBeenCalledWith("/sync/sources/seek", {
      enabled: false,
      collector: "owned_browser",
    }),
  );
  expect(post).not.toHaveBeenCalled();
});
