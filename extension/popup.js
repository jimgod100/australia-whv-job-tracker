let captured = null;
let nativeCapture = null;
document.querySelector('#capture').addEventListener('click', async () => {
  const output = document.querySelector('#status');
  const download = document.querySelector('#download');
  download.disabled = true;
  captured = null;
  nativeCapture = null;
  document.querySelector('#send-local').disabled = true;
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ['adapters/seek.js', 'adapters/indeed.js', 'adapters/backpacker.js', 'adapters/generic.js', 'capture.js'] });
    const [result] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: async generic => {
      try { return { data: await globalThis.whvCapture(document, location.href, generic), pageUrl: location.href }; }
      catch (error) { return { error: error.message }; }
    }, args: [document.querySelector('#generic').checked] });
    if (result.result.error) throw new Error(result.result.error);
    captured = result.result.data;
    const provider = captured.events[0]?.provider;
    if (['seek', 'indeed', 'backpacker_jobboard'].includes(provider)) {
      nativeCapture = { version: 1, capture_id: crypto.randomUUID(), provider,
        page_url: result.result.pageUrl, captured_at: new Date().toISOString(), events: captured.events };
      document.querySelector('#send-local').disabled = false;
    }
    output.textContent = `${captured.events.length} visible records captured. Review before exporting.`;
    document.querySelector('#preview').textContent = JSON.stringify(captured, null, 2);
    download.disabled = false;
  } catch (error) { output.textContent = error.message || 'Capture failed; no data sent.'; }
});
document.querySelector('#send-local').addEventListener('click', async () => {
  const button = document.querySelector('#send-local');
  const output = document.querySelector('#status');
  if (!nativeCapture) return;
  button.disabled = true;
  try {
    const granted = await chrome.permissions.request({ permissions: ['nativeMessaging'] });
    if (!granted) throw new Error('Local bridge permission was not granted. JSON export remains available.');
    const result = await chrome.runtime.sendNativeMessage('au.whv_tracker.evidence', {
      operation: 'stage_capture', capture: nativeCapture,
    });
    if (!result?.ok) throw new Error('Local bridge is unavailable or rejected the capture. Check its installation and Docker.');
    output.textContent = `${result.created} new evidence records, ${result.duplicates} duplicates. Review them in Activity Inbox.`;
  } catch (error) {
    output.textContent = error.message || 'Local import failed. Captured records remain available for JSON export.';
  } finally { button.disabled = false; }
});
document.querySelector('#download').addEventListener('click', () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(captured, null, 2)], { type: 'application/json' }));
  const link = document.createElement('a');
  link.href = url; link.download = 'whv-application-evidence.json'; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
