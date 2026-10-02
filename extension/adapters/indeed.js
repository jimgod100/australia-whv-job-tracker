globalThis.whvAdapterRegistry ??= [];
globalThis.whvAdapterRegistry.push({
  provider: "indeed",
  hosts: ["indeed.com", "www.indeed.com", "au.indeed.com", "myjobs.indeed.com"],
  records:
    '[data-application-record], [data-testid="application-card"], [data-testid="myjobs-application-card"], [data-jobkey]',
  read(record, { text, visible }) {
    if (!record.hasAttribute("data-jobkey")) return null;
    const title = record.querySelector(
      '[data-tn-element="atw-JobInfo"] [role="heading"] a',
    );
    const companyLocation = record.querySelector(
      ".atw-JobInfo-companyLocation",
    );
    const status = text(record, ".atw-StatusTag-description span");
    const header = record.querySelector('[data-tn-element="atw-JobInfo"]');
    const date =
      header?.innerText.match(/Applied on Indeed on [^\n]+/)?.[0] ?? null;
    // A visible day/month without a year cannot be turned into an exact date.
    return {
      title: visible(title)
        ? [...title.childNodes]
            .filter((node) => node.nodeType === 3)
            .map((node) => node.textContent)
            .join("")
            .trim()
        : null,
      company: companyLocation
        ? text(companyLocation, "span:first-child")
        : null,
      location: companyLocation
        ? text(companyLocation, "span:nth-child(2)")
        : null,
      status,
      rawDate: date,
      applicationDate: null,
    };
  },
  title: '[data-field="title"], [data-testid="job-title"], a[href*="jk="]',
  company: '[data-field="company"], [data-testid="company-name"]',
  status: '[data-field="status"], [data-testid="application-status"]',
  date: '[data-field="application-date"], time[datetime]',
  link: 'a[href*="jk="]',
  externalId(url) {
    return new URL(url).searchParams.get("jk");
  },
});
