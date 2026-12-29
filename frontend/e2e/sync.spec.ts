import { expect, test } from "@playwright/test";

test("ordinary Chrome source shows collector contact and safe reauthentication", async ({
  page,
}, info) => {
  await page.route("**/api/sync/sources", (route) =>
    route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({
        items: [
          {
            provider: "seek",
            enabled: true,
            collector: "ordinary_chrome",
            collector_last_seen_at: null,
            auth_status: "login_required",
            last_attempt_at: null,
            last_success_at: null,
            next_run_at: null,
            records_seen: 0,
            records_created: 0,
            records_updated: 0,
            consecutive_failures: 1,
            requires_reauthentication: true,
            last_error_code: "login_required",
            last_error_message: "Sign in using your normal Chrome profile.",
          },
        ],
        worker_last_heartbeat: new Date().toISOString(),
      }),
    }),
  );
  await page.goto("/sync");
  await expect(
    page.getByText("Collector: Ordinary Chrome extension"),
  ).toBeVisible();
  await expect(
    page.getByText(/Chrome collector not recently observed/),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Open SEEK history" }),
  ).toHaveAttribute("href", "https://au.seek.com/my-activity/applied-jobs");
  await expect(
    page.getByRole("button", { name: "Sync SEEK now" }),
  ).toBeDisabled();
  await expect(page.getByRole("button", { name: "Connect SEEK" })).toHaveCount(
    0,
  );
  await page.screenshot({
    path: info.outputPath("ordinary-chrome-sync.png"),
    fullPage: true,
  });
});

test("Sources / Sync shows the fourth service heartbeat and explicit backfill controls", async ({
  page,
}) => {
  await page.goto("/sync");
  await expect(
    page.getByRole("heading", { name: "Sources / Sync" }),
  ).toBeVisible();
  await expect(page.getByText(/Worker: Running/)).toBeVisible();
  for (const provider of ["Gmail", "SEEK", "Indeed", "Backpacker Job Board"]) {
    await expect(
      page.getByRole("button", { name: `Enable ${provider}`, exact: true }),
    ).toBeVisible();
  }
  await page
    .getByRole("button", { name: "Last 180 days", exact: true })
    .click();
  await expect(page.getByLabel("Gmail historical start")).toHaveValue(
    new Date(Date.now() - 180 * 86400000).toISOString().slice(0, 10),
  );
  await expect(
    page.getByRole("button", { name: "Start Gmail backfill" }),
  ).toBeDisabled();
  await expect(
    page.getByRole("heading", { name: "Historical reconciliation" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Review activity" }),
  ).toHaveAttribute("href", "/activity");
});

test("authentication UI offers user sign-in and verification without credential entry", async ({
  page,
}) => {
  await page.route("**/api/sync/authentication-current", (route) =>
    route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({
        id: "fictional-session",
        provider: "seek",
        status: "awaiting_user",
        viewer_url: "http://localhost:6080/vnc_lite.html#fictional-only",
      }),
    }),
  );
  await page.route(
    "**/api/sync/authentication/fictional-session/verify",
    (route) =>
      route.fulfill({
        contentType: "application/json",
        body: JSON.stringify({ status: "validating" }),
      }),
  );
  await page.goto("/sync");
  await expect(
    page.getByRole("heading", { name: "SEEK authentication" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Open local sign-in browser" }),
  ).toHaveAttribute("rel", "noopener noreferrer");
  await page
    .getByRole("button", { name: "Verify history & close browser" })
    .click();
  await expect(
    page
      .getByRole("status")
      .filter({ hasText: "Checking authenticated history access." }),
  ).toBeVisible();
  await expect(page.locator('input[type="password"]')).toHaveCount(0);
});
