/* Read DOM text only. No page script execution, login, cookies, backend scraping or mailbox access. */
globalThis.whvCapture = async function capture(doc, pageUrl, generic = false, batchOffset = null) {
  const url = new URL(pageUrl);
  if (!["https:", "http:"].includes(url.protocol))
    throw new Error("Only visible HTTP(S) pages can be captured.");
  const registry = globalThis.whvAdapterRegistry;
  const adapter =
    registry.find((item) => item.hosts.includes(url.hostname)) ??
    (generic
      ? registry.find((item) => item.provider === "company_site")
      : null);
  if (!adapter)
    throw new Error(
      "Unsupported site. Choose explicit generic capture or use manual evidence import.",
    );
  if (!globalThis.crypto?.subtle)
    throw new Error(
      "Capture requires a secure HTTPS page or local loopback origin.",
    );
  const visible = (element) =>
    !!element &&
    !element.closest('[hidden], [aria-hidden="true"]') &&
    !!element.getClientRects().length &&
    getComputedStyle(element).visibility !== "hidden";
  const text = (record, selector) => {
    const element = record.querySelector(selector);
    return visible(element)
      ? (element.innerText ?? element.textContent ?? "").trim()
      : null;
  };
  const allRecords = (
    typeof adapter.records === "function"
      ? adapter.records(doc)
      : [...doc.querySelectorAll(adapter.records)]
  ).filter(visible);
  if (batchOffset !== null && (!Number.isInteger(batchOffset) || batchOffset < 0))
    throw new Error("Invalid capture batch offset.");
  if (allRecords.length > 100 && batchOffset === null)
    throw new Error("Capture at most 100 visible records per page.");
  const records = batchOffset === null ? allRecords : allRecords.slice(batchOffset, batchOffset + 100);
  const events = [];
  const exactDate = (value) =>
    value &&
    /^\d{4}-\d{2}-\d{2}$/.test(value) &&
    !Number.isNaN(Date.parse(value)) &&
    new Date(value).toISOString().slice(0, 10) === value
      ? value
      : null;
  for (const record of records) {
    const extracted = adapter.read?.(record, { text, visible });
    const title =
      (extracted ? extracted.title : text(record, adapter.title))?.slice(
        0,
        250,
      ) || null;
    const company =
      (extracted ? extracted.company : text(record, adapter.company))?.slice(
        0,
        200,
      ) || null;
    const status =
      (extracted ? extracted.status : text(record, adapter.status))?.slice(
        0,
        200,
      ) || null;
    const link = record.querySelector(adapter.link);
    let jobUrl = null;
    if (visible(link) && link.getAttribute("href")) {
      const candidate = new URL(link.getAttribute("href"), pageUrl);
      if (
        ["https:", "http:"].includes(candidate.protocol) &&
        !candidate.username &&
        !candidate.password
      )
        jobUrl = candidate.href;
    }
    const dateElement = record.querySelector(adapter.date);
    const rawDate = extracted
      ? extracted.rawDate
      : visible(dateElement)
        ? dateElement.getAttribute("datetime") || dateElement.textContent.trim()
        : null;
    // Preserve unknown/relative dates in excerpt. Only ISO date+timezone becomes occurrence.
    let occurred = null;
    if (
      rawDate &&
      exactDate(rawDate.slice(0, 10)) &&
      /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}.*(?:Z|[+-]\d{2}:\d{2})$/.test(rawDate) &&
      !Number.isNaN(Date.parse(rawDate))
    )
      occurred = new Date(rawDate).toISOString();
    const externalId = extracted?.externalId ?? (jobUrl ? adapter.externalId(jobUrl) : null);
    if (!title && !company && !jobUrl && !extracted?.applicationId) continue;
    const identityParts = [
      adapter.provider,
      url.hostname,
      externalId ?? jobUrl,
      title,
      company,
      rawDate,
      status,
    ];
    if (extracted?.applicationId) identityParts.push(extracted.applicationId);
    const identity = JSON.stringify(identityParts);
    const bytes = await crypto.subtle.digest(
      "SHA-256",
      new TextEncoder().encode(identity),
    );
    const fingerprint = [...new Uint8Array(bytes)]
      .map((value) => value.toString(16).padStart(2, "0"))
      .join("");
    const candidateDate = extracted
      ? extracted.applicationDate
      : rawDate && /^\d{4}-\d{2}-\d{2}(?:$|T)/.test(rawDate)
        ? rawDate.slice(0, 10)
        : null;
    const applicationDate = exactDate(candidateDate);
    events.push({
      provider: adapter.provider,
      provider_event_id: fingerprint,
      source_type: "platform_status",
      direction: "platform",
      source_url: jobUrl,
      subject: [title, company].filter(Boolean).join(" — "),
      occurred_at: status?.toLowerCase() === "applied" ? occurred : null,
      raw_metadata: {
        ...(extracted?.applicationId ? { platform_application_id: extracted.applicationId } : {}),
        title,
        company,
        external_job_id: externalId,
        platform_status: status,
        application_date: applicationDate,
        location:
          (extracted
            ? extracted.location
            : text(record, '[data-field="location"]')
          )?.slice(0, 200) || null,
      },
      evidence_excerpt: [title, company, status, rawDate]
        .filter(Boolean)
        .join(" | ")
        .slice(0, 4000),
    });
  }
  if (!events.length && !(batchOffset !== null && allRecords.length > 0 && batchOffset >= allRecords.length))
    throw new Error(
      "No supported visible application records found. No data sent. Export/copy visible records manually; site markup may have changed.",
    );
  return batchOffset === null ? { events } : { events, visible_record_count: allRecords.length };
};
