import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { EvidenceReview } from "@/components/evidence-review";
import { EvidenceTimeline } from "@/components/evidence-timeline";
import { ActivityInbox } from "@/components/activity-inbox";
import { api, post } from "@/lib/api";
import type { ExternalEvent } from "@/lib/evidence-types";

vi.mock("@/lib/api", async (original) => ({
  ...(await original<typeof import("@/lib/api")>()),
  api: vi.fn(),
  post: vi.fn(),
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
const event: ExternalEvent = {
  id: "e1",
  revision: 1,
  provider: "gmail",
  provider_event_id: "fixture-message",
  provider_thread_id: "fixture-thread",
  source_type: "sent_email",
  direction: "outgoing",
  source_url: "https://mail.google.com/mail/u/0/#all/fixture",
  sender: "fixture@example.test",
  recipients: ["careers@example.test"],
  subject: "Application — Vintage Cellar Hand",
  occurred_at: "2026-09-15T09:00:00Z",
  captured_at: "2026-09-30T09:00:00Z",
  evidence_excerpt: "Fictional application evidence",
  proposed_status: "Applied",
  proposed_fields: { applied_at: "2026-09-15", application_method: "Email" },
  match_confidence: "High",
  match_reasons: [
    "Company exact normalized match",
    "Title exact normalized match",
  ],
  candidate_job_ids: ["j1"],
  review_status: "pending",
  reviewed_at: null,
  resulting_application_event_id: null,
  job: {
    id: "j1",
    title: "Vintage Cellar Hand",
    company: "Fictional Winery",
    current_status: "Interested",
  },
};
beforeEach(() => vi.clearAllMocks());

describe("External evidence review", () => {
  it("shows current versus proposed and submits explicit approved fields", async () => {
    vi.mocked(post).mockResolvedValue({ ...event, review_status: "approved" });
    const saved = vi.fn();
    render(<EvidenceReview event={event} onSaved={saved} />);
    expect(screen.getByText("Current status:").textContent).toContain(
      "Interested",
    );
    expect(screen.getByText("Proposed status:").textContent).toContain(
      "Applied",
    );
    expect(post).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Approve changes" }));
    await waitFor(() => expect(saved).toHaveBeenCalled());
    expect(post).toHaveBeenCalledWith("/activity/e1/approve", {
      revision: 1,
      status: "Applied",
      fields: event.proposed_fields,
      review_actor: "user",
    });
  });
  it("dismisses evidence without submitting application changes", async () => {
    vi.mocked(post).mockResolvedValue({});
    const saved = vi.fn();
    render(<EvidenceReview event={event} onSaved={saved} />);
    fireEvent.click(screen.getByRole("button", { name: "Dismiss evidence" }));
    await waitFor(() => expect(saved).toHaveBeenCalled());
    expect(post).toHaveBeenCalledWith("/activity/e1/dismiss", { revision: 1 });
  });
  it("requires matching an unmatched job before approval", async () => {
    vi.mocked(api).mockResolvedValue({
      items: [
        {
          id: "j1",
          title: "Vintage Cellar Hand",
          company: "Fictional Winery",
          location: "Tanunda",
          application: { status: "Interested" },
        },
      ],
    });
    vi.mocked(post).mockResolvedValue({});
    const saved = vi.fn();
    render(
      <EvidenceReview
        event={{ ...event, job: null, review_status: "needs_match" }}
        onSaved={saved}
      />,
    );
    expect(
      screen.queryByRole("button", { name: "Approve changes" }),
    ).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Find job"), {
      target: { value: "Winery" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search jobs" }));
    await screen.findByRole("option", { name: /Vintage Cellar Hand/ });
    fireEvent.change(screen.getByLabelText("Match job"), {
      target: { value: "j1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save match" }));
    await waitFor(() =>
      expect(post).toHaveBeenCalledWith("/activity/e1/match", {
        revision: 1,
        job_id: "j1",
      }),
    );
  });
  it("surfaces a stale review conflict and does not claim approval", async () => {
    vi.mocked(post).mockRejectedValue(
      new Error("Application changed since matching"),
    );
    const saved = vi.fn();
    render(<EvidenceReview event={event} onSaved={saved} />);
    fireEvent.click(screen.getByRole("button", { name: "Approve changes" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Application changed since matching",
    );
    expect(saved).not.toHaveBeenCalled();
  });
  it("shows approval provenance in the evidence timeline", async () => {
    vi.mocked(api).mockResolvedValue({
      application: { status: "Applied" },
      discovery: { date: "2026-09-10", source: "ChatGPT Daily Search" },
      sources: [],
      external_events: [
        {
          ...event,
          review_status: "approved",
          reviewed_at: "2026-09-30T09:00:00Z",
          review_actor: "user",
          resulting_application_event_id: "history-fixture",
          resolved_source_url:
            "https://mail.google.com/mail/?authuser=fixture%40example.test#all/fixture-message",
        },
      ],
    });
    render(<EvidenceTimeline jobId="j1" />);
    expect(
      await screen.findByText("Provider event ID: fixture-message"),
    ).toBeInTheDocument();
    expect(screen.getByText("User approved 30 Sept 2026")).toBeInTheDocument();
    expect(
      screen.getByText("Canonical history event: history-fixture"),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open evidence" })).toHaveAttribute(
      "href",
      "https://mail.google.com/mail/?authuser=fixture%40example.test#all/fixture-message",
    );
  });
  it("loads activity and exposes the matching queue", async () => {
    vi.mocked(api).mockImplementation(async (path) =>
      path === "/gmail/status"
        ? { enabled: false, connected: false }
        : path.startsWith("/activity")
          ? { items: [event], total: 1, page: 1, page_size: 20 }
          : { items: [], total: 0 },
    );
    render(<ActivityInbox />);
    expect(
      await screen.findByText("1 evidence records in this queue"),
    ).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Review queue"), {
      target: { value: "needs_match" },
    });
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith(
        "/activity?page=1&review_status=needs_match",
      ),
    );
  });
});

it.each([
  ["delegated_agent", "Delegated agent"],
  ["system", "System automation"],
  ["legacy_unknown", "Reviewer unknown (legacy)"],
] as const)("renders %s without claiming a personal click", (actor, label) => {
  render(
    <EvidenceReview
      event={{
        ...event,
        review_status: "approved",
        reviewed_at: "2026-09-30T09:00:00Z",
        review_actor: actor,
        review_note: "Fictional authorization context",
      }}
      onSaved={vi.fn()}
    />,
  );
  expect(
    screen.getByText(
      (_, element) =>
        element?.tagName === "P" &&
        element.textContent?.startsWith(label) === true,
    ),
  ).toBeInTheDocument();
  expect(
    screen.getByText("Review note: Fictional authorization context"),
  ).toBeInTheDocument();
  expect(screen.queryByText(/User approved/)).not.toBeInTheDocument();
});
