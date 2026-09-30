globalThis.whvAdapterRegistry ??= [];
globalThis.whvAdapterRegistry.push({
  provider: "seek",
  hosts: ["seek.com.au", "www.seek.com.au"],
  records: '[data-application-record], [data-testid="application-card"], [data-testid="applicationHistoryCard"]',
  title: '[data-field="title"], [data-testid="job-title"], a[href*="/job/"]',
  company: '[data-field="company"], [data-testid="company-name"]',
  status: '[data-field="status"], [data-testid="application-status"]',
  date: '[data-field="application-date"], time[datetime]',
  link: 'a[href*="/job/"]',
  externalId(url) { return new URL(url).pathname.match(/\/job\/(\d+)/)?.[1] ?? null; }
});
