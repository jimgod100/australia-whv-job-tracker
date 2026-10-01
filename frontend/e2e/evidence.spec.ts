import { expect, test } from "@playwright/test";
import path from "node:path";

test("external fixture requires matching and approval before canonical status changes", async ({
  page,
  request,
}) => {
  const marker = `Evidence E2E ${Date.now()}`;
  const response = await request.post("/api/jobs", {
    data: {
      title: marker,
      company: "Fictional Evidence Winery",
      location: "Tanunda",
      is_demo: true,
    },
  });
  expect(response.ok()).toBeTruthy();
  const job = await response.json();
  const staged = await request.post("/api/activity/import", {
    data: {
      events: [
        {
          provider: "gmail",
          provider_event_id: marker,
          provider_thread_id: marker,
          direction: "outgoing",
          subject: `Application fixture ${marker}`,
          occurred_at: "2026-09-15T09:00:00Z",
          evidence_excerpt: "Fictional evidence only; no mailbox connection",
          raw_metadata: {},
        },
      ],
    },
  });
  expect(staged.ok()).toBeTruthy();
  const event = (await staged.json()).items[0];
  expect(event.review_status).toBe("needs_match");
  await page.goto("/activity");
  await page.getByLabel("Review queue").selectOption("needs_match");
  const card = page.getByRole("region", {
    name: `Evidence Application fixture ${marker}`,
  });
  await card.getByLabel("Find job").fill(marker);
  await card.getByRole("button", { name: "Search jobs" }).click();
  await expect(
    card.getByLabel("Match job").locator(`option[value="${job.id}"]`),
  ).toHaveCount(1);
  await card.getByLabel("Match job").selectOption(job.id);
  await card.getByRole("button", { name: "Save match" }).click();
  await expect(card).toHaveCount(0);
  await page.getByLabel("Review queue").selectOption("pending");
  await expect(card.getByText("Current status:")).toContainText("Not reviewed");
  await card.screenshot({ path: "../docs/screenshots/activity-evidence.png" });
  expect(
    (await (await request.get(`/api/jobs/${job.id}`)).json()).application
      .status,
  ).toBe("Not reviewed");
  await card.getByRole("button", { name: "Approve changes" }).click();
  await expect(card).toHaveCount(0);
  const updated = (await (await request.get(`/api/jobs/${job.id}`)).json())
    .application;
  expect(updated.status).toBe("Applied");
  expect(updated.applied_at).toBe("2026-09-15");
  expect(
    updated.history.at(-1).changes.external_evidence.provider_event_id,
  ).toBe(marker);
  await page.goto(`/jobs/${job.id}`);
  await expect(page.getByText(`Provider event ID: ${marker}`)).toBeVisible();
  await expect(page.getByText(/User approved/)).toBeVisible();
  await request.delete(`/api/jobs/${job.id}`);
});

for (const fixture of [
  { provider: "seek", url: "https://www.seek.com.au/job/123456", id: "123456" },
  {
    provider: "indeed",
    url: "https://au.indeed.com/viewjob?jk=fixture123",
    id: "fixture123",
  },
  {
    provider: "backpacker_jobboard",
    url: "https://www.backpackerjobboard.com.au/job/12345/fixture",
    id: "12345",
  },
]) {
  test(`${fixture.provider} adapter captures visible fixture records idempotently`, async ({
    page,
  }) => {
    await page.route(fixture.url, (route) =>
      route.fulfill({
        contentType: "text/html; charset=utf-8",
        body: `<article data-application-record><a data-field="title" href="${fixture.url}">Fixture Cellar Hand</a><span data-field="company">Fictional Wines</span><span data-field="status">Applied</span><time datetime="2026-09-15">15 September 2026</time></article><article hidden data-application-record><span data-field="title">Hidden record</span></article>`,
      }),
    );
    await page.goto(fixture.url);
    for (const script of [
      "adapters/seek.js",
      "adapters/indeed.js",
      "adapters/backpacker.js",
      "adapters/generic.js",
      "capture.js",
    ])
      await page.addScriptTag({ path: path.resolve("../extension", script) });
    const capture = () =>
      page.evaluate(async (url) => {
        const fn = (
          globalThis as unknown as {
            whvCapture: (
              doc: Document,
              url: string,
            ) => Promise<{
              events: {
                provider: string;
                provider_event_id: string;
                occurred_at: string | null;
                raw_metadata: Record<string, unknown>;
              }[];
            }>;
          }
        ).whvCapture;
        return fn(document, url);
      }, fixture.url);
    const first = await capture(),
      second = await capture();
    expect(first.events).toHaveLength(1);
    expect(first).toEqual(second);
    expect(first.events[0].provider).toBe(fixture.provider);
    expect(first.events[0].raw_metadata.external_job_id).toBe(fixture.id);
    expect(first.events[0].raw_metadata.application_date).toBe("2026-09-15");
    expect(first.events[0].occurred_at).toBeNull();
  });
}

test("unsupported sites require explicit generic capture", async ({ page }) => {
  await page.setContent(
    '<article data-application-record><span data-field="title">Fixture position</span></article>',
  );
  for (const script of ["adapters/generic.js", "capture.js"])
    await page.addScriptTag({ path: path.resolve("../extension", script) });
  const result = await page.evaluate(async () => {
    const fn = (
      globalThis as unknown as {
        whvCapture: (
          doc: Document,
          url: string,
          generic?: boolean,
        ) => Promise<unknown>;
      }
    ).whvCapture;
    try {
      await fn(document, "https://example.test/applications");
      return "unexpected";
    } catch (error) {
      return (error as Error).message;
    }
  });
  expect(result).toContain("Unsupported site");
});

for (const observed of [
  {
    provider: "seek",
    url: "https://au.seek.com/my-activity/applied-jobs",
    html: `<div><div><h4><span role="button"><span>Job Title </span>Fixture Cellar Hand</span></h4><span><span>Advertiser </span>Fictional Wines</span><span><span>Location </span>Tanunda SA</span><button aria-label="More options">Options</button></div><div><span>Applied on SEEK</span><span>9 Sep 2026 <span>nine September, two thousand and twenty-six</span></span></div></div><div><h4><span role="button"><span>Job Title </span>Fixture Packing</span></h4><span><span>Advertiser </span>Fictional Packing</span><button aria-label="More options">Options</button><span>Visited employer’s application site</span><span>16 Sep 2026</span></div>`,
  },
  {
    provider: "indeed",
    url: "https://myjobs.indeed.com",
    html: `<div data-jobkey="fixture-abc"><header data-tn-element="atw-JobInfo"><div class="atw-StatusTag-description"><span>Applied</span></div><div role="heading" aria-level="2"><a href="https://au.indeed.com/viewjob?jk=fixture-abc">Fixture Process Worker<span hidden>job description opens in a new window</span></a></div><div class="atw-JobInfo-companyLocation"><span>Fictional Production</span><span>Adelaide SA</span></div><span aria-hidden="true" data-testid="jobStatusDateShort">Applied on Indeed on 21 Sep</span><span>Applied on Indeed on 21 Sep</span></header><span>Job closed or expired on Indeed</span><span>This employer typically responds within 1 day</span></div>`,
  },
]) {
  test(`${observed.provider} anonymized observed markup retains literal status and unknown dates`, async ({
    page,
    request,
  }) => {
    await page.route(observed.url, (route) =>
      route.fulfill({
        contentType: "text/html; charset=utf-8",
        body: observed.html,
      }),
    );
    await page.goto(observed.url);
    for (const script of [
      "adapters/seek.js",
      "adapters/indeed.js",
      "capture.js",
    ])
      await page.addScriptTag({ path: path.resolve("../extension", script) });
    const capture = await page.evaluate(
      async (url) =>
        (
          globalThis as unknown as {
            whvCapture: (
              doc: Document,
              url: string,
            ) => Promise<{
              events: {
                provider: string;
                occurred_at: null;
                raw_metadata: Record<string, unknown>;
              }[];
            }>;
          }
        ).whvCapture(document, url),
      observed.url,
    );
    expect(capture.events).toHaveLength(observed.provider === "seek" ? 2 : 1);
    expect(capture.events[0].raw_metadata.title).toBe(
      observed.provider === "seek"
        ? "Fixture Cellar Hand"
        : "Fixture Process Worker",
    );
    expect(capture.events[0].raw_metadata.application_date).toBe(
      observed.provider === "seek" ? "2026-09-09" : null,
    );
    expect(
      capture.events.every((event) => event.occurred_at === null),
    ).toBeTruthy();
    if (observed.provider === "seek")
      expect(capture.events[1].raw_metadata.application_date).toBeNull();
    const response = await request.post("/api/activity/import", {
      data: capture,
    });
    expect(response.ok()).toBeTruthy();
    const imported = await response.json();
    expect(imported.items[0].proposed_status).toBe("Applied");
    if (observed.provider === "seek")
      expect(imported.items[1].proposed_status).toBeNull();
    expect(
      (
        await (
          await request.post("/api/activity/import", { data: capture })
        ).json()
      ).created,
    ).toBe(0);
    for (const event of imported.items)
      await request.post(`/api/activity/${event.id}/dismiss`, {
        data: { revision: event.revision },
      });
  });
}

test("relative and impossible calendar dates never become occurrence or application dates", async ({
  page,
}) => {
  const url = "https://www.seek.com.au/job/999";
  await page.route(url, (route) =>
    route.fulfill({
      contentType: "text/html; charset=utf-8",
      body: ["3 days ago", "2026-02-30", "2026-02-30T09:00:00Z"]
        .map(
          (date, index) =>
            `<article data-application-record><span data-field="title">Fixture role ${index}</span><span data-field="status">Applied</span><span data-field="application-date">${date}</span></article>`,
        )
        .join(""),
    }),
  );
  await page.goto(url);
  for (const script of ["adapters/seek.js", "capture.js"])
    await page.addScriptTag({ path: path.resolve("../extension", script) });
  const captured = await page.evaluate(
    async (url) =>
      (
        globalThis as unknown as {
          whvCapture: (
            doc: Document,
            url: string,
          ) => Promise<{
            events: {
              occurred_at: string | null;
              raw_metadata: { application_date: string | null };
            }[];
          }>;
        }
      ).whvCapture(document, url),
    url,
  );
  expect(captured.events).toHaveLength(3);
  for (const event of captured.events) {
    expect(event.occurred_at).toBeNull();
    expect(event.raw_metadata.application_date).toBeNull();
  }
});
