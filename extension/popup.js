let captured = null;
document.querySelector('#capture').addEventListener('click', async () => {
  const output = document.querySelector('#status');
  const download = document.querySelector('#download');
  download.disabled = true;
  captured = null;
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ['adapters/seek.js', 'adapters/indeed.js', 'adapters/backpacker.js', 'adapters/generic.js', 'capture.js'] });
    const [result] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: async generic => {
      try { return { data: await globalThis.whvCapture(document, location.href, generic) }; }
      catch (error) { return { error: error.message }; }
    }, args: [document.querySelector('#generic').checked] });
    if (result.result.error) throw new Error(result.result.error);
    captured = result.result.data;
    output.textContent = `${captured.events.length} visible records captured. Review before exporting.`;
    document.querySelector('#preview').textContent = JSON.stringify(captured, null, 2);
    download.disabled = false;
  } catch (error) { output.textContent = error.message || 'Capture failed; no data sent.'; }
});
document.querySelector('#download').addEventListener('click', () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(captured, null, 2)], { type: 'application/json' }));
  const link = document.createElement('a');
  link.href = url; link.download = 'whv-application-evidence.json'; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
