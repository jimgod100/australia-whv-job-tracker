/* Bounded navigation of one newly created account-history tab. */
globalThis.whvCollectHistory = async function (work) {
  const urls = {
    seek: "https://au.seek.com/my-activity/applied-jobs",
    indeed: "https://myjobs.indeed.com/",
    backpacker_jobboard: "https://www.backpackerjobboard.com.au/applications/",
  };
  const adapter = {
    seek: "seek",
    indeed: "indeed",
    backpacker_jobboard: "backpacker",
  }[work.provider];
  if (work.page_url !== urls[work.provider] || !adapter)
    throw new Error("parsing_failure");
  const tab = await chrome.tabs.create({ url: "about:blank", active: false });
  const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  async function read(action = "read") {
    const state = await chrome.tabs.get(tab.id);
    if (state.status !== "complete") return { loading: true };
    if (!state.url) throw new Error("login_required");
    const actual = new URL(state.url),
      expected = new URL(work.page_url);
    if (
      actual.origin !== expected.origin ||
      actual.pathname.replace(/\/$/, "") !==
        expected.pathname.replace(/\/$/, "")
    )
      throw new Error("login_required");
    if (
      !(await chrome.permissions.contains({
        origins: [`${expected.origin}/*`],
      }))
    )
      throw new Error("unavailable");
    let result;
    try {
      result = await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: (provider, command) =>
          typeof globalThis.whvReadHistory === "function"
            ? globalThis.whvReadHistory(provider, command)
            : { needsScripts: true },
        args: [work.provider, action],
      });
      if (result[0]?.result?.needsScripts) {
        await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          files: [`adapters/${adapter}.js`, "capture.js", "history-reader.js"],
        });
        result = await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          func: (provider, command) =>
            globalThis.whvReadHistory(provider, command),
          args: [work.provider, action],
        });
      }
    } catch {
      return { loading: true };
    }
    const value = result[0]?.result;
    if (!value) throw new Error("parsing_failure");
    if (value.error) throw new Error(value.error);
    return value;
  }
  try {
    for (let attempt = 0; attempt < 50; attempt++) {
      if ((await chrome.tabs.get(tab.id)).status === "complete") break;
      await pause(100);
    }
    await chrome.tabs.update(tab.id, { url: work.page_url });
    for (let attempt = 0; attempt < 50; attempt++) {
      const state = await chrome.tabs.get(tab.id);
      if (
        state.status === "complete" &&
        state.url !== "about:blank" &&
        (!state.pendingUrl || state.pendingUrl === state.url)
      )
        break;
      if (attempt === 49) throw new Error("network_unavailable");
      await pause(200);
    }
    const events = new Map();
    let previousPage = "";
    let limit = false;
    let explicitlyEmpty = false;
    for (let page = 0; page < 20; page++) {
      let data;
      for (let attempt = 0; attempt < 20; attempt++) {
        data = await read();
        const fingerprint = data.events
          ?.map((e) => e.provider_event_id)
          .join("|");
        if (!data.loading && (!previousPage || fingerprint !== previousPage))
          break;
        if (attempt === 19) throw new Error("markup_changed");
        await pause(500);
      }
      if (data.empty) {
        explicitlyEmpty = events.size === 0;
        break;
      }
      let stable = 0;
      let count = data.visible_record_count;
      for (let scroll = 0; scroll < 20; scroll++) {
        await read("scroll");
        await pause(300);
        const next = await read();
        if (next.loading) throw new Error("markup_changed");
        stable = next.visible_record_count === count ? stable + 1 : 0;
        data = next;
        count = next.visible_record_count;
        if (stable >= 2) break;
        if (scroll === 19) limit = true;
      }
      for (const event of data.events)
        events.set(event.provider_event_id, event);
      previousPage = data.events.map((e) => e.provider_event_id).join("|");
      if (events.size >= 500 || data.visible_record_count > 500) {
        limit = true;
        break;
      }
      if (!(await read("next")).more) break;
      if (page === 19) limit = true;
      await pause(500);
    }
    const sorted = [...events.values()]
      .sort((a, b) => {
        const day = (e) =>
          e.occurred_at || e.raw_metadata.application_date || "9999";
        return (
          day(a).localeCompare(day(b)) ||
          a.provider_event_id.localeCompare(b.provider_event_id)
        );
      })
      .slice(0, 500);
    if (!sorted.length && !explicitlyEmpty) throw new Error("markup_changed");
    const batches = [];
    const capacity = 21 - work.sequence;
    for (
      let offset = 0;
      offset < sorted.length || (!sorted.length && offset === 0);
      offset += 100
    ) {
      if (batches.length === capacity) {
        limit = true;
        break;
      }
      batches.push({
        operation: "browser_batch",
        provider: work.provider,
        run_id: work.run_id,
        owner: work.owner,
        sequence: work.sequence + batches.length,
        final: false,
        limit_reached: false,
        capture: {
          version: 1,
          capture_id: crypto.randomUUID(),
          provider: work.provider,
          page_url: work.page_url,
          captured_at: new Date().toISOString(),
          explicitly_empty: explicitlyEmpty,
          events: sorted.slice(offset, offset + 100),
        },
      });
    }
    batches.at(-1).final = true;
    batches.at(-1).limit_reached = limit;
    if (
      new TextEncoder().encode(JSON.stringify(batches)).length > 2_500_000 ||
      batches.some(
        (b) => new TextEncoder().encode(JSON.stringify(b)).length > 700_000,
      )
    )
      throw new Error("parsing_failure");
    return { provider: work.provider, batches, next: 0 };
  } finally {
    // This invocation closes only the tab it just created, never a pre-existing user tab.
    await chrome.tabs.remove(tab.id).catch(() => {});
  }
};
