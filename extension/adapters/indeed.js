globalThis.whvAdapterRegistry ??= [];
globalThis.whvAdapterRegistry.push({
  provider: "indeed",
  hosts: ["indeed.com", "www.indeed.com", "au.indeed.com"],
  records: '[data-application-record], [data-testid="application-card"], [data-testid="myjobs-application-card"]',
  title: '[data-field="title"], [data-testid="job-title"], a[href*="jk="]',
  company: '[data-field="company"], [data-testid="company-name"]',
  status: '[data-field="status"], [data-testid="application-status"]',
  date: '[data-field="application-date"], time[datetime]',
  link: 'a[href*="jk="]',
  externalId(url) { return new URL(url).searchParams.get("jk"); }
});
