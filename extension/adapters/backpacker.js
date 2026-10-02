globalThis.whvAdapterRegistry ??= [];
globalThis.whvAdapterRegistry.push({
  provider: "backpacker_jobboard",
  hosts: ["backpackerjobboard.com.au", "www.backpackerjobboard.com.au"],
  records: '[data-application-record], .application-history-item, .application-card, #manage-applications tr:has(td)',
  read(record, { text, visible }) {
    if (!record.closest('#manage-applications')) return null;
    const cells = record.querySelectorAll('td');
    if (cells.length !== 3 || !visible(cells[0]) || !visible(cells[1])) return null;
    const activity = cells[0].innerText;
    const job = cells[1].innerText;
    const status = activity.match(/\bStatus:\s*(Sent|Viewed|Deleted)\b/)?.[1] ?? null;
    const rawDate = activity.match(/\bDate:\s*(\d{2}\/\d{2}\/\d{4}\s+\d{2}:\d{2})/)?.[1] ?? null;
    const day = rawDate?.match(/^(\d{2})\/(\d{2})\/(\d{4})/);
    return {
      title: text(cells[1], 'a[href*="/job/"]') || job.match(/Job title:\s*(.*?)\s*Job status:/s)?.[1]?.trim() || null,
      company: null,
      location: null,
      status,
      rawDate,
      applicationDate: day && status === 'Sent' ? `${day[3]}-${day[2]}-${day[1]}` : null,
      applicationId: activity.match(/Application ID:\s*(\d+)/)?.[1] ?? null,
      externalId: job.match(/Job ID:\s*(\d+)/)?.[1] ?? null,
    };
  },
  title: '[data-field="title"], .job-title, a[href*="/job/"]',
  company: '[data-field="company"], .company-name',
  status: '[data-field="status"], .application-status',
  date: '[data-field="application-date"], time[datetime]',
  link: 'a[href*="/job/"]',
  externalId(url) { return new URL(url).pathname.match(/\/job\/(\d+)/)?.[1] ?? null; }
});
