const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { webcrypto } = require('node:crypto');

function popup({ granted = true, sendError = false, provider = 'seek' } = {}) {
  const elements = new Map();
  const messages = [];
  const permissionRequests = [];
  const document = {
    querySelector(selector) {
      if (!elements.has(selector)) elements.set(selector, {
        checked: false, disabled: false, textContent: '', handlers: {},
        addEventListener(name, handler) { this.handlers[name] = handler; },
      });
      return elements.get(selector);
    },
  };
  let scripts = 0;
  const chrome = {
    tabs: { query: async () => [{ id: 17 }] },
    scripting: { executeScript: async () => (++scripts % 2 === 1 ? [] : [{ result: {
      pageUrl: 'https://au.seek.com/my-activity/applied-jobs',
      data: { events: [{ provider, provider_event_id: 'fixture-id' }] },
    } }]) },
    permissions: { request: async (value) => { permissionRequests.push(value); return granted; } },
    runtime: { sendNativeMessage: async (host, message) => {
      messages.push({ host, message });
      if (sendError) throw new Error('Fixture host unavailable');
      return { ok: true, created: 1, duplicates: 0, replayed: false };
    } },
  };
  const context = vm.createContext({ document, chrome, crypto: webcrypto, Date, URL, Blob,
    setTimeout, console });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../../extension/popup.js'), 'utf8'), context);
  return { document, messages, permissionRequests,
    click: (selector) => document.querySelector(selector).handlers.click() };
}

test('capture does not request native permission or send data', async () => {
  const state = popup();
  await state.click('#capture');
  assert.equal(state.messages.length, 0);
  assert.equal(state.permissionRequests.length, 0);
  assert.equal(state.document.querySelector('#send-local').disabled, false);
});

test('explicit send preserves capture identity on retry and reports staging', async () => {
  const state = popup();
  await state.click('#capture');
  await state.click('#send-local');
  await state.click('#send-local');
  assert.equal(state.messages.length, 2);
  assert.equal(state.messages[0].host, 'au.whv_tracker.evidence');
  assert.equal(state.messages[0].message.capture.capture_id, state.messages[1].message.capture.capture_id);
  assert.equal(state.messages[0].message.capture.page_url, 'https://au.seek.com/my-activity/applied-jobs');
  assert.equal(state.messages[0].message.operation, 'stage_capture');
  assert.match(state.document.querySelector('#status').textContent, /Review them in Activity Inbox/);
});

test('permission refusal never forwards a capture', async () => {
  const state = popup({ granted: false });
  await state.click('#capture');
  await state.click('#send-local');
  assert.equal(state.messages.length, 0);
  assert.match(state.document.querySelector('#status').textContent, /not granted/);
  assert.equal(state.document.querySelector('#download').disabled, false);
});

test('unavailable host leaves the original capture exportable', async () => {
  const state = popup({ sendError: true });
  await state.click('#capture');
  await state.click('#send-local');
  assert.equal(state.document.querySelector('#download').disabled, false);
  assert.equal(state.document.querySelector('#send-local').disabled, false);
  assert.match(state.document.querySelector('#status').textContent, /unavailable/);
});

test('generic capture cannot invoke the board bridge', async () => {
  const state = popup({ provider: 'company_site' });
  await state.click('#capture');
  await state.click('#send-local');
  assert.equal(state.messages.length, 0);
  assert.equal(state.document.querySelector('#send-local').disabled, true);
});
