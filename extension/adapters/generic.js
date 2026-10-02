globalThis.whvAdapterRegistry ??= [];
globalThis.whvAdapterRegistry.push({
  provider: "company_site",
  hosts: [],
  records: '[data-application-record]',
  title: '[data-field="title"]',
  company: '[data-field="company"]',
  status: '[data-field="status"]',
  date: '[data-field="application-date"], time[datetime]',
  link: '[data-field="job-url"]',
  externalId() { return null; }
});
