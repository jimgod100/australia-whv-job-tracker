globalThis.whvAdapterRegistry ??= [];
globalThis.whvAdapterRegistry.push({
  provider: "seek",
  hosts: ["seek.com.au", "www.seek.com.au", "au.seek.com"],
  records(doc) {
    const fixture = [
      ...doc.querySelectorAll(
        '[data-application-record], [data-testid="application-card"], [data-testid="applicationHistoryCard"]',
      ),
    ];
    const live = [...doc.querySelectorAll('h4 [role="button"]')]
      .map((title) => {
        let card = title.parentElement;
        // Activity has no semantic card wrapper. Bound ancestry by one job title
        // and the visible activity status, never generated CSS class names.
        for (
          let depth = 0;
          card && depth < 12;
          depth++, card = card.parentElement
        ) {
          if (card.querySelectorAll('h4 [role="button"]').length !== 1)
            return null;
          if (
            card.querySelector('button[aria-label="More options"]') &&
            /(?:Applied on SEEK|Viewed by employer|Visited employer[’']s application site)/.test(
              card.innerText,
            )
          )
            return card;
        }
        return null;
      })
      .filter(Boolean);
    return [...new Set([...fixture, ...live])];
  },
  read(record, { visible }) {
    const heading = record.querySelector('h4 [role="button"]');
    if (!heading) return null; // Generic fields remain supported for older fixtures.
    const direct = (element) =>
      [...element.childNodes]
        .filter((node) => node.nodeType === 3)
        .map((node) => node.textContent)
        .join("")
        .trim();
    const labelled = (label) => {
      const element = [...record.querySelectorAll("span")].find(
        (span) => span.textContent.trim() === label,
      );
      return element && visible(element.parentElement)
        ? direct(element.parentElement)
        : null;
    };
    const statusElement = [...record.querySelectorAll("span")].find((span) =>
      /^(Applied on SEEK|Viewed by employer|Visited employer[’']s application site)$/.test(
        span.textContent.trim(),
      ),
    );
    const status =
      statusElement && visible(statusElement)
        ? statusElement.textContent.trim()
        : null;
    const dateElement = statusElement?.nextElementSibling;
    const rawDate = (visible(dateElement) ? dateElement.textContent : "").match(
      /\b(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4})\b/,
    );
    let applicationDate = null;
    if (rawDate && status === "Applied on SEEK") {
      const month =
        [
          "Jan",
          "Feb",
          "Mar",
          "Apr",
          "May",
          "Jun",
          "Jul",
          "Aug",
          "Sep",
          "Oct",
          "Nov",
          "Dec",
        ].indexOf(rawDate[2]) + 1;
      applicationDate = `${rawDate[3]}-${String(month).padStart(2, "0")}-${rawDate[1].padStart(2, "0")}`;
    }
    return {
      title: visible(heading) ? direct(heading) : null,
      company: labelled("Advertiser"),
      status,
      rawDate: rawDate?.[0] ?? null,
      applicationDate,
      location: labelled("Location"),
    };
  },
  title: '[data-field="title"], [data-testid="job-title"], a[href*="/job/"]',
  company: '[data-field="company"], [data-testid="company-name"]',
  status: '[data-field="status"], [data-testid="application-status"]',
  date: '[data-field="application-date"], time[datetime]',
  link: 'a[href*="/job/"]',
  externalId(url) {
    return new URL(url).pathname.match(/\/job\/(\d+)/)?.[1] ?? null;
  },
});
