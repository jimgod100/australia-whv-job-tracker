importScripts("browser-collector.js");
const HOST = "au.whv_tracker.evidence";
const ORIGINS = {
  seek: "https://au.seek.com/*",
  indeed: "https://myjobs.indeed.com/*",
  backpacker_jobboard: "https://www.backpackerjobboard.com.au/*",
};
const FAILURE_CODES = new Set([
  "login_required",
  "session_expired",
  "captcha",
  "provider_blocked",
  "markup_changed",
  "network_unavailable",
  "unavailable",
  "parsing_failure",
]);
let pumping = null;
async function send(message) {
  const reply = await chrome.runtime.sendNativeMessage(HOST, message);
  if (!reply?.ok) {
    const error = new Error("Local Tracker unavailable or request rejected");
    error.code = reply?.code;
    throw error;
  }
  return reply;
}
async function permitted(provider) {
  return (
    !!ORIGINS[provider] &&
    chrome.permissions.contains({
      origins: [ORIGINS[provider]],
      permissions: ["nativeMessaging"],
    })
  );
}
async function ensureAlarm() {
  if (!(await chrome.alarms.get("whv-sync")))
    await chrome.alarms.create("whv-sync", { periodInMinutes: 20 });
}
async function saveQueue(provider, value) {
  const { queues = {} } = await chrome.storage.local.get("queues");
  if (value) queues[provider] = value;
  else delete queues[provider];
  await chrome.storage.local.set({ queues });
}
async function flush(queue) {
  while (queue.next < queue.batches.length) {
    const { enabled = [] } = await chrome.storage.local.get("enabled");
    if (!enabled.includes(queue.provider) || !(await permitted(queue.provider)))
      return false;
    try {
      await send(queue.batches[queue.next]);
    } catch (error) {
      if (error.code !== "lease_expired") throw error;
      const { work } = await send({
        operation: "poll_browser",
        providers: [queue.provider],
      });
      if (!work) return false;
      if (work.provider !== queue.provider)
        throw new Error("Unexpected provider lease");
      const remaining = queue.batches.slice(queue.next);
      if (remaining.length > 21 - work.sequence) return false;
      queue.batches = remaining.map((batch, index) => ({
        ...batch,
        owner: work.owner,
        run_id: work.run_id,
        sequence: work.sequence + index,
        capture: { ...batch.capture, capture_id: crypto.randomUUID() },
      }));
      queue.next = 0;
      await saveQueue(queue.provider, queue);
      continue;
    }
    queue.next++;
    await saveQueue(queue.provider, queue);
  }
  await saveQueue(queue.provider, null);
  await chrome.storage.local.set({
    lastStatus: `${queue.provider}: completed at ${new Date().toLocaleString()}`,
  });
  return true;
}
async function pump() {
  const saved = await chrome.storage.local.get([
    "enabled",
    "queues",
    "pendingDisables",
  ]);
  for (const provider of saved.pendingDisables || [])
    await send({ operation: "configure_browser", provider, enabled: false });
  await chrome.storage.local.set({ pendingDisables: [] });
  const enabled = saved.enabled || [];
  for (const queue of Object.values(saved.queues || {})) {
    if (
      !enabled.includes(queue.provider) ||
      !(await permitted(queue.provider))
    ) {
      await saveQueue(queue.provider, null);
      continue;
    }
    await flush(queue);
  }
  const { queues = {} } = await chrome.storage.local.get("queues");
  const providers = [];
  for (const provider of enabled)
    if (!queues[provider] && (await permitted(provider)))
      providers.push(provider);
  if (!providers.length) return;
  const { work } = await send({ operation: "poll_browser", providers });
  if (!work) return;
  if (!providers.includes(work.provider))
    throw new Error("Unexpected provider lease");
  let queue;
  try {
    queue = await globalThis.whvCollectHistory(work);
  } catch (error) {
    const code = FAILURE_CODES.has(error.message)
      ? error.message
      : "network_unavailable";
    await send({
      operation: "browser_failure",
      provider: work.provider,
      run_id: work.run_id,
      owner: work.owner,
      code,
    });
    await chrome.storage.local.set({
      lastStatus: `${work.provider}: ${code}. See Sources / Sync.`,
    });
    return;
  }
  const state = await chrome.storage.local.get("enabled");
  if (!(state.enabled || []).includes(work.provider)) return;
  await saveQueue(work.provider, queue);
  await flush(queue);
}
function wake() {
  if (!pumping)
    pumping = pump()
      .catch(async () => {
        await chrome.storage.local.set({
          lastStatus:
            "Local Tracker unavailable or request rejected. Open Sources / Sync; pending evidence is retained.",
        });
      })
      .finally(() => {
        pumping = null;
      });
  return pumping;
}
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "whv-sync") void wake();
});
chrome.runtime.onStartup.addListener(() => {
  void ensureAlarm().then(wake);
});
chrome.runtime.onInstalled.addListener(() => {
  void ensureAlarm();
});
chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (
    sender.id !== chrome.runtime.id ||
    !ORIGINS[message.provider] ||
    typeof message.enabled !== "boolean" ||
    message.type !== "configure_sync"
  )
    return false;
  (async () => {
    if (message.enabled && !(await permitted(message.provider)))
      throw new Error(
        "Grant this site's permission before enabling synchronization.",
      );
    if (message.enabled && pumping) await pumping;
    let state = await chrome.storage.local.get(["enabled", "pendingDisables"]);
    if (!message.enabled) {
      await chrome.storage.local.set({
        enabled: (state.enabled || []).filter((p) => p !== message.provider),
        pendingDisables: [
          ...new Set([...(state.pendingDisables || []), message.provider]),
        ],
      });
      await saveQueue(message.provider, null);
    }
    await send({
      operation: "configure_browser",
      provider: message.provider,
      enabled: message.enabled,
    });
    state = await chrome.storage.local.get(["enabled", "pendingDisables"]);
    const enabled = (state.enabled || []).filter((p) => p !== message.provider);
    if (message.enabled) enabled.push(message.provider);
    await chrome.storage.local.set({
      enabled,
      pendingDisables: (state.pendingDisables || []).filter(
        (p) => p !== message.provider,
      ),
    });
    await saveQueue(message.provider, null);
    await ensureAlarm();
    respond({ ok: true });
    if (message.enabled) void wake();
  })().catch((error) => respond({ ok: false, error: error.message }));
  return true;
});
void ensureAlarm();
