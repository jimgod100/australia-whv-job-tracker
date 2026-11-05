const origins = {
  seek: "https://au.seek.com/*",
  indeed: "https://myjobs.indeed.com/*",
  backpacker_jobboard: "https://www.backpackerjobboard.com.au/*",
};
const label = {
  seek: "SEEK",
  indeed: "Indeed",
  backpacker_jobboard: "Backpacker",
};
async function renderSettings() {
  const state = await chrome.storage.local.get(["enabled", "lastStatus"]);
  document.querySelector("#background-status").textContent =
    state.lastStatus ||
    "Background collection is disabled until you enable a source.";
  for (const provider of Object.keys(origins))
    document.querySelector(`#sync-${provider}`).textContent =
      `${(state.enabled || []).includes(provider) ? "Reconnect" : "Enable"} ${label[provider]}`;
}
for (const provider of Object.keys(origins)) {
  document
    .querySelector(`#sync-${provider}`)
    .addEventListener("click", async () => {
      try {
        const granted = await chrome.permissions.request({
          origins: [origins[provider]],
          permissions: ["nativeMessaging"],
        });
        if (!granted)
          throw new Error(
            "Site permission was not granted; collection remains disabled.",
          );
        const result = await chrome.runtime.sendMessage({
          type: "configure_sync",
          provider,
          enabled: true,
        });
        if (!result?.ok)
          throw new Error(
            result?.error || "Local Tracker could not enable this source.",
          );
        await renderSettings();
      } catch (error) {
        document.querySelector("#background-status").textContent =
          error.message;
      }
    });
  document
    .querySelector(`#stop-${provider}`)
    .addEventListener("click", async () => {
      try {
        const result = await chrome.runtime.sendMessage({
          type: "configure_sync",
          provider,
          enabled: false,
        });
        if (!result?.ok)
          throw new Error(
            result?.error ||
              "Local Tracker unavailable; disable the source in Sources / Sync.",
          );
        await renderSettings();
      } catch (error) {
        document.querySelector("#background-status").textContent =
          error.message;
      }
    });
}
void renderSettings();
