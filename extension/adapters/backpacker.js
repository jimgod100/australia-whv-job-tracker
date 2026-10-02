globalThis.whvAdapterRegistry ??= [];
globalThis.whvAdapterRegistry.push({
  provider: "backpacker_jobboard",
  hosts: ["backpackerjobboard.com.au", "www.backpackerjobboard.com.au"],
  records: '[data-application-record], .application-history-item, .application-card',
  title: '[data-field="title"], .job-title, a[href*="/job/"]',
  company: '[data-field="company"], .company-name',
  status: '[data-field="status"], .application-status',
  date: '[data-field="application-date"], time[datetime]',
  link: 'a[href*="/job/"]',
  externalId(url) { return new URL(url).pathname.match(/\/job\/(\d+)/)?.[1] ?? null; }
});
