/* Fixed history-page reader in the extension's isolated world. Never reads credentials. */
globalThis.whvReadHistory = async function (provider, action = "read") {
  const urls = {
    seek: "https://au.seek.com/my-activity/applied-jobs",
    indeed: "https://myjobs.indeed.com/",
    backpacker_jobboard: "https://www.backpackerjobboard.com.au/applications/",
  };
  const expected = new URL(urls[provider]);
  const current = new URL(location.href);
  if (
    current.origin !== expected.origin ||
    current.pathname.replace(/\/$/, "") !== expected.pathname.replace(/\/$/, "")
  )
    return { error: "login_required" };
  if (
    [...current.searchParams.keys()].some(
      (key) => !["page", "offset", "start"].includes(key),
    )
  )
    return { error: "markup_changed" };
  const visible = (e) =>
    e &&
    !e.closest('[hidden],[aria-hidden="true"]') &&
    e.getClientRects().length > 0 &&
    getComputedStyle(e).visibility !== "hidden";
  if ([...document.querySelectorAll('input[type="password"]')].some(visible))
    return { error: "session_expired" };
  const body = document.body.innerText;
  if (
    [...document.querySelectorAll("h1,h2")].some(
      (e) =>
        visible(e) && e.textContent.trim() === "Sorry, you have been blocked",
    ) &&
    /you are unable to access/i.test(body)
  )
    return { error: "provider_blocked" };
  if (
    /verify you are human|performing security verification|verifying you are human|checking your browser|unusual traffic|complete the captcha/i.test(
      body,
    )
  )
    return { error: "captcha" };
  const applied = [...document.querySelectorAll('[role="tab"]')].filter(
    (e) => visible(e) && e.textContent.trim() === "Applied",
  );
  if (
    provider === "indeed" &&
    applied.length === 1 &&
    applied[0].getAttribute("aria-selected") !== "true"
  ) {
    applied[0].click();
    return { loading: true };
  }
  if (action === "scroll") {
    window.scrollBy(0, 900);
    return { scrolled: true };
  }
  if (action === "next") {
    const next = [
      ...document.querySelectorAll(
        'a[rel="next"],a[aria-label="Next page"],button[aria-label="Next page"],a[aria-label="Next"],button[aria-label="Next"]',
      ),
    ].filter(
      (e) =>
        visible(e) && !e.disabled && e.getAttribute("aria-disabled") !== "true",
    );
    if (!next.length) return { more: false };
    if (next.length !== 1) return { error: "markup_changed" };
    const href = next[0].getAttribute("href");
    if (href) {
      const target = new URL(href, location.href);
      if (
        target.origin !== expected.origin ||
        target.pathname !== current.pathname ||
        target.username ||
        target.password ||
        [...target.searchParams.keys()].some(
          (k) => !["page", "offset", "start"].includes(k),
        )
      )
        return { error: "markup_changed" };
    }
    next[0].click();
    return { more: true };
  }
  try {
    const first = await globalThis.whvCapture(
      document,
      location.href,
      false,
      0,
    );
    const events = [...first.events];
    for (
      let offset = 100;
      offset < Math.min(first.visible_record_count, 500);
      offset += 100
    ) {
      events.push(
        ...(await globalThis.whvCapture(document, location.href, false, offset))
          .events,
      );
    }
    return { events, visible_record_count: first.visible_record_count };
  } catch {
    const historyContext = document.querySelector('[role="tablist"], h1, h2');
    if (
      visible(historyContext) &&
      /\b(?:you (?:haven't|have not) applied|no (?:job )?applications(?: yet| found)?|you have no applications)\b/i.test(
        body,
      )
    )
      return { events: [], empty: true, visible_record_count: 0 };
    return { loading: true };
  }
};
