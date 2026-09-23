import { expect, test } from "@playwright/test";

test("create, assess, apply, search and archive a job", async ({
  page,
  request,
}) => {
  const title = `E2E Cellar Hand ${Date.now()}`;
  let jobId = "";
  try {
    await page.goto("/jobs/new");
    await page.getByLabel("Job title *", { exact: true }).fill(title);
    await page
      .getByLabel("Company *", { exact: true })
      .fill("Fictional E2E Employer");
    await page.getByLabel("Location *", { exact: true }).fill("Tanunda");
    await page.getByLabel("Postcode", { exact: true }).fill("5352");
    await page
      .getByLabel("Region", { exact: true })
      .selectOption("Barossa Valley");
    await page
      .getByLabel("Job URL", { exact: true })
      .fill("https://example.com/e2e/" + Date.now());
    await page
      .getByLabel("Copied original advertisement")
      .fill("Fictional copied advertisement for browser testing.");
    await page.getByRole("button", { name: "Save job", exact: true }).click();
    await expect(page).toHaveURL(/\/jobs\/[a-f0-9-]+$/);
    jobId = page.url().split("/").pop()!;
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await expect(
      page.getByText("Unclear / requires verification", { exact: true }),
    ).toBeVisible();
    await page.getByLabel("Application status").selectOption("Applied");
    await page.getByLabel("CV version used").fill("Winery v2");
    await page.getByLabel("Follow-up date").fill("2027-03-12");
    await page.getByRole("button", { name: "Save application" }).click();
    await expect(page.getByText("Application saved")).toBeVisible();
    await page.reload();
    await expect(page.getByLabel("Application status")).toHaveValue("Applied");
    await expect(page.getByLabel("CV version used")).toHaveValue("Winery v2");
    await expect(page.getByLabel("Follow-up date")).toHaveValue("2027-03-12");
    await page.getByText(/Application history/).click();
    await expect(page.locator(".history-event")).toHaveCount(2);
    await page.goto("/jobs");
    await page.getByRole("textbox", { name: "Search jobs" }).fill(title);
    await expect(page.locator("tbody tr")).toHaveCount(1);
    await page.getByText("Filter opportunities").click();
    await page.getByLabel("Priority", { exact: true }).selectOption("High");
    await expect(page.getByText("No matching opportunities")).toBeVisible();
    await page.getByLabel("Priority", { exact: true }).selectOption("");
    await expect(page.locator("tbody tr")).toHaveCount(1);
    await page.getByRole("button", { name: "Archive", exact: true }).click();
    await expect(page.getByText("No matching opportunities")).toBeVisible();
  } finally {
    if (jobId) await request.delete(`/api/jobs/${jobId}`);
  }
});

test("dashboard, navigation and responsive layout", async ({ page }) => {
  const failures: string[] = [];
  page.on("pageerror", (e) => failures.push(e.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Your search, at a glance." }),
  ).toBeVisible();
  await expect(
    page.getByText("Recently discovered", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Loading your workspace…")).not.toBeVisible();
  await page.screenshot({
    path: "../docs/screenshots/dashboard-desktop.png",
    fullPage: true,
  });
  for (const [href, heading] of [
    ["/applications", "Your applications"],
    ["/companies", "Companies"],
    ["/analytics", "Job search analytics"],
    ["/settings", "Settings"],
  ]) {
    await page.goto(href);
    await expect(
      page.getByRole("heading", { name: heading, exact: true }),
    ).toBeVisible();
  }
  await page.goto("/jobs");
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await page.screenshot({
    path: "../docs/screenshots/jobs-desktop.png",
    fullPage: true,
  });
  await page.locator("tbody tr").first().getByRole("link").click();
  await expect(
    page.getByRole("heading", { name: "Job information", exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: "../docs/screenshots/job-detail-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(
    page.getByText("Recently discovered", { exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: "../docs/screenshots/dashboard-mobile.png",
    fullPage: true,
  });
  expect(failures).toEqual([]);
});

test("duplicate merge retains the other application and source", async ({
  page,
  request,
}) => {
  const title = `E2E Duplicate Review ${Date.now()}`;
  const payload = {
    title,
    company: "Fictional Merge Example",
    location: "Renmark",
  };
  const firstResponse = await request.post("/api/jobs", {
    data: {
      ...payload,
      source: "SEEK",
      source_url: `https://example.com/seek/${Date.now()}`,
    },
  });
  expect(firstResponse.status()).toBe(201);
  const first = await firstResponse.json();
  const second = await (
    await request.post("/api/jobs", {
      data: {
        ...payload,
        source: "company career page",
        source_url: `https://example.com/careers/${Date.now()}`,
      },
    })
  ).json();
  try {
    await request.patch(`/api/applications/${second.application.id}`, {
      data: { status: "Interview", notes: "Keep this historical application" },
    });
    await page.goto(`/jobs/${first.id}`);
    await expect(
      page.getByRole("heading", { name: /Potential duplicate/ }),
    ).toBeVisible();
    await page
      .locator(".duplicate-item")
      .filter({ has: page.locator(`a[href="/jobs/${second.id}"]`) })
      .getByRole("button", { name: "Merge into this job", exact: true })
      .click();
    await page
      .getByRole("button", { name: "Confirm merge into this job" })
      .click();
    await expect(
      page.getByRole("heading", { name: "Retained merged records" }),
    ).toBeVisible();
    const saved = await (await request.get(`/api/jobs/${first.id}`)).json();
    expect(saved.sources).toHaveLength(2);
    expect(saved.merged_records[0].application.notes).toBe(
      "Keep this historical application",
    );
    expect(saved.merged_records[0].application.status).toBe("Interview");
    expect(saved.application.status).toBe("Not reviewed");
  } finally {
    await request.delete(`/api/jobs/${first.id}`);
    await request.delete(`/api/jobs/${second.id}`);
  }
});

test("eligibility promotion without evidence fails and cross-origin mutation is denied", async ({
  page,
  request,
}) => {
  const title = `E2E Evidence ${Date.now()}`;
  const created = await (
    await request.post("/api/jobs", {
      data: {
        title,
        company: "Fictional Evidence Example",
        location: "Adelaide",
      },
    })
  ).json();
  try {
    await page.goto(`/jobs/${created.id}`);
    await page.getByRole("button", { name: "Edit job" }).click();
    await page
      .getByLabel("Assessment status", { exact: true })
      .selectOption("Confirmed eligible");
    await page.getByRole("button", { name: "Save changes" }).click();
    await expect(
      page.getByRole("alert").filter({ hasText: "evidence source" }),
    ).toBeVisible();
    const saved = await (await request.get(`/api/jobs/${created.id}`)).json();
    expect(saved.specified_work_status).toBe("Unclear / requires verification");
    const blocked = await request.patch(`/api/jobs/${created.id}`, {
      headers: { Origin: "https://untrusted.example" },
      data: { priority: "High" },
    });
    expect(blocked.status()).toBe(403);
  } finally {
    await request.delete(`/api/jobs/${created.id}`);
  }
});
