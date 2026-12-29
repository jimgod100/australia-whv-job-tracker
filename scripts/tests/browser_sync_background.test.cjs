const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {webcrypto} = require('node:crypto');
const source = fs.readFileSync(path.join(__dirname, '../../extension/background.js'), 'utf8');

function work(provider = 'seek') {
  return {provider, run_id: '11111111-1111-4111-8111-111111111111', owner: '22222222-2222-4222-8222-222222222222', sequence: 1, page_url: 'https://au.seek.com/my-activity/applied-jobs'};
}
function queue(lease = work()) {
  return {provider: lease.provider, next: 0, batches: [{operation: 'browser_batch', ...lease,
    capture: {capture_id: webcrypto.randomUUID(), captured_at: '2026-11-01T08:00:00Z', events: [{provider_event_id: 'fictional'}]}, final: true}]};
}
function runtime({state = {}, native = async () => ({ok: true, work: null}), permission = true, collect = async lease => queue(lease)} = {}) {
  const calls = [], collections = [], handlers = {};
  const chrome = {
    storage: {local: {
      get: async keys => Object.fromEntries((Array.isArray(keys) ? keys : [keys]).filter(k => k in state).map(k => [k, structuredClone(state[k])])),
      set: async values => Object.assign(state, structuredClone(values)),
    }},
    permissions: {contains: async () => permission},
    alarms: {get: async () => null, create: async () => {}, onAlarm: {addListener: f => {handlers.alarm = f;}}},
    runtime: {id: 'fictional-extension', sendNativeMessage: async (host, message) => {
      assert.equal(host, 'au.whv_tracker.evidence'); calls.push(structuredClone(message)); return native(message);
    }, onStartup: {addListener: f => {handlers.start = f;}}, onInstalled: {addListener: f => {handlers.install = f;}}, onMessage: {addListener: f => {handlers.message = f;}}},
  };
  const context = vm.createContext({chrome, crypto: webcrypto, Date, console, importScripts: () => {}});
  context.whvCollectHistory = async lease => {collections.push(lease); return collect(lease);};
  vm.runInContext(source, context);
  return {state, calls, collections, handlers, wake: () => vm.runInContext('wake()', context),
    configure: (provider, enabled, sender = 'fictional-extension') => new Promise(resolve => {
      const accepted = handlers.message({type: 'configure_sync', provider, enabled}, {id: sender}, resolve);
      if (!accepted) resolve(null);
    })};
}

test('disabled or unpermitted sources never claim work', async () => {
  const disabled = runtime(); await disabled.wake(); assert.equal(disabled.calls.length, 0);
  const denied = runtime({state: {enabled: ['seek']}, permission: false});
  await denied.wake(); assert.equal(denied.calls.length, 0);
  assert.equal((await denied.configure('seek', true)).ok, false);
  assert.equal(denied.calls.length, 0);
});

test('lost acknowledgment survives a new service worker and changes canonical state once', async () => {
  const state = {enabled: ['seek']};
  const receipts = new Set(); let approvals = 0; let drop = true; let claimed = false;
  const native = async message => {
    if (message.operation === 'poll_browser') { if (claimed) return {ok: true, work: null}; claimed = true; return {ok: true, work: work()}; }
    if (message.operation === 'browser_batch') {
      if (!receipts.has(message.capture.capture_id)) {receipts.add(message.capture.capture_id); approvals++;}
      if (drop) {drop = false; throw new Error('Fictional lost reply');}
      return {ok: true, replayed: true, counts: {}};
    }
    throw new Error('Unexpected operation');
  };
  const first = runtime({state, native}); await first.wake();
  assert.equal(state.queues.seek.next, 0); const identity = state.queues.seek.batches[0].capture.capture_id;
  const restarted = runtime({state, native}); await restarted.wake();
  assert.equal(approvals, 1); assert.equal(Object.keys(state.queues).length, 0);
  assert.equal(restarted.calls[0].capture.capture_id, identity);
  assert.equal(restarted.collections.length, 0);
});

test('expired lease is reacquired without changing the observation timestamp', async () => {
  const pending = queue(); const originalTime = pending.batches[0].capture.captured_at;
  const state = {enabled: ['seek'], queues: {seek: pending}}; let stale = true;
  const result = runtime({state, native: async message => {
    if (message.operation === 'poll_browser') return {ok: true, work: {...work(), owner: '33333333-3333-4333-8333-333333333333'}};
    if (stale) {stale = false; return {ok: false, code: 'lease_expired'};}
    return {ok: true, counts: {}, replayed: false};
  }});
  await result.wake();
  const resent = result.calls.find(m => m.owner === '33333333-3333-4333-8333-333333333333');
  assert.equal(resent.capture.captured_at, originalTime);
  assert.notEqual(resent.capture.capture_id, pending.batches[0].capture.capture_id);
  assert.equal(Object.keys(state.queues).length, 0);
});

test('an authentication-blocked queue does not strand another source', async () => {
  const state = {enabled: ['seek', 'indeed'], queues: {seek: queue()}}; let leased = false;
  const result = runtime({state, native: async message => {
    if (message.operation === 'browser_batch' && message.provider === 'seek') return {ok: false, code: 'lease_expired'};
    if (message.operation === 'poll_browser') {
      if (!message.providers.includes('indeed') || leased) return {ok: true, work: null};
      leased = true; return {ok: true, work: work('indeed')};
    }
    return {ok: true};
  }});
  await result.wake();
  assert.equal(result.collections.length, 1); assert.equal(result.collections[0].provider, 'indeed');
  assert.ok(state.queues.seek); assert.equal(state.queues.indeed, undefined);
});

test('disabling while Tracker is offline stops local reads and retries the disable later', async () => {
  const state = {enabled: ['seek'], queues: {seek: queue()}};
  const offline = runtime({state, native: async () => {throw new Error('offline');}});
  assert.equal((await offline.configure('seek', false)).ok, false);
  assert.deepEqual(state.enabled, []); assert.deepEqual(state.pendingDisables, ['seek']);
  const online = runtime({state}); await online.wake();
  assert.equal(online.calls[0].operation, 'configure_browser'); assert.equal(online.calls[0].enabled, false);
  assert.deepEqual(state.pendingDisables, []); assert.equal(online.collections.length, 0);
});

test('simultaneous wakeups share one collection and foreign messages cannot configure it', async () => {
  const result = runtime({state: {enabled: ['seek']}, native: async message => message.operation === 'poll_browser' ? {ok: true, work: work()} : {ok: true}});
  await Promise.all([result.wake(), result.wake()]); assert.equal(result.collections.length, 1);
  const calls = result.calls.length;
  assert.equal(await result.configure('seek', true, 'foreign-extension'), null);
  assert.equal(result.calls.length, calls);
});

test('provider exceptions become sanitized failure codes', async () => {
  const result = runtime({state: {enabled: ['seek']}, collect: async () => {throw new Error('private raw details');}, native: async message => message.operation === 'poll_browser' ? {ok: true, work: work()} : {ok: true}});
  await result.wake();
  const failure = result.calls.find(m => m.operation === 'browser_failure');
  assert.equal(failure.code, 'network_unavailable');
  assert.ok(!JSON.stringify(result.state).includes('private raw details'));
});
