import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";

test("re-advertisement attaches evidence without changing a rejected application", async ({
  page,
  request,
}) => {
  const title = `Repost E2E ${randomUUID()}`;
  const original = await (
    await request.post("/api/jobs", {
      data: {
        title,
        company: title + " Demo",
        location: "Barossa",
        date_posted: "2026-01-01",
      },
    })
  ).json();
  try {
    await request.patch(`/api/applications/${original.application.id}`, {
      data: {
        status: "Rejected",
        applied_at: "2026-01-02",
        rejection_date: "2026-01-04",
      },
    });
    await page.goto("/imports");
    await page
      .getByLabel("Advertisements or export")
      .fill(
        `Title: ${title}\nCompany: ${title} Demo\nLocation: Barossa\nState: SA\nDate posted: 2026-09-20\nURL: https://example.com/repost-${randomUUID()}`,
      );
    await page.getByRole("button", { name: "Extract for review" }).click();
    await expect(
      page.getByRole("button", { name: "Attach to existing job" }),
    ).toBeDisabled();
    await expect(
      page.getByText(
        /Possible new advertisement for a previously rejected position/,
      ),
    ).toBeVisible();
    await page.getByRole("checkbox", { name: /I reviewed/ }).check();
    await page.getByRole("button", { name: "Attach to existing job" }).click();
    await expect(
      page.getByRole("heading", { name: "0 awaiting review" }),
    ).toBeVisible();
    const saved = await (await request.get(`/api/jobs/${original.id}`)).json();
    expect(saved.application.status).toBe("Rejected");
    expect(saved.sources).toHaveLength(2);
    expect(saved.application.history).toHaveLength(3);
  } finally {
    await request.delete(`/api/jobs/${original.id}`);
  }
});

test("batch review survives reload, imports once and exposes application workflow", async ({
  page,
  request,
}) => {
  const marker = `Import E2E ${randomUUID()}`;
  const first = `Title: ${marker} Cellar Hand\nCompany: ${marker} Winery\nLocation: Barossa\nState: SA`;
  const second = `Title: ${marker} Packer\nCompany: ${marker} Production\nLocation: Riverland\nState: SA`;
  await page.goto("/imports");
  await page
    .getByLabel("Advertisements or export")
    .fill(`${first}\n---\n${second}`);
  await page.getByRole("button", { name: "Extract for review" }).click();
  await expect(
    page.getByRole("heading", { name: "2 awaiting review" }),
  ).toBeVisible();
  const resume = page.getByLabel("Resume a saved batch");
  await expect(resume).toBeEnabled();
  const batchId = await resume.inputValue();
  expect(batchId).toMatch(/^[a-f0-9-]{36}$/);
  await page.reload();
  await page.getByLabel("Resume a saved batch").selectOption(batchId);
  await expect(
    page.getByRole("heading", { name: "2 awaiting review" }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Select ready advertisements" })
    .click();
  await page.getByRole("button", { name: "Import selected (2)" }).click();
  await expect(
    page.getByRole("heading", { name: "0 awaiting review" }),
  ).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: "../docs/screenshots/import-review-complete.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "Open job" }).first().click();
  await page.getByLabel("Application status").selectOption("Applied");
  await page.getByRole("button", { name: "Save application" }).click();
  await expect(page.getByText("Application saved")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Application status")).toHaveValue("Applied");
  const jobs = await (
    await request.get(`/api/jobs?q=${encodeURIComponent(marker)}`)
  ).json();
  expect(jobs.total).toBe(2);
  for (const job of jobs.items) await request.delete(`/api/jobs/${job.id}`);
});

test("CSV upload shows missing facts and requires corrections before approval", async ({
  page,
  request,
}) => {
  const marker = `CSV E2E ${randomUUID()}`;
  await page.goto("/imports");
  await page.getByLabel("Load a text, CSV or JSON file").setInputFiles({
    name: "jobs.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(
      `title,company,location,state\n${marker},${marker} Company,,SA`,
    ),
  });
  await page.getByRole("button", { name: "Extract for review" }).click();
  await expect(
    page.getByRole("button", { name: "Approve and import" }),
  ).toBeDisabled();
  await page.getByLabel("location", { exact: true }).fill("Adelaide");
  await page.getByRole("button", { name: "Save corrections" }).click();
  await expect(
    page.getByRole("button", { name: "Approve and import" }),
  ).toBeEnabled();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: "../docs/screenshots/import-review.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.getByRole("button", { name: "Approve and import" }).click();
  await expect(
    page.getByRole("heading", { name: "0 awaiting review" }),
  ).toBeVisible();
  const jobs = await (
    await request.get(`/api/jobs?q=${encodeURIComponent(marker)}`)
  ).json();
  expect(jobs.items[0].specified_work_status).toBe(
    "Unclear / requires verification",
  );
  await request.delete(`/api/jobs/${jobs.items[0].id}`);
});
