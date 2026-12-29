import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  disconnectQuota, fetchQuota, QUOTA_CHANGED, QUOTA_STORAGE_KEY, quotaHeaders, savedQuota,
} from '../src/lib/onlineQuota.ts';

function browser(t, disconnect, { storageBlocked = false, refreshFails = false } = {}) {
  const previous = new Map();
  function use(name, value) {
    previous.set(name, Object.getOwnPropertyDescriptor(globalThis, name));
    Object.defineProperty(globalThis, name, { configurable: true, value });
  }
  t.after(() => {
    for (const [name, descriptor] of previous) {
      if (descriptor) Object.defineProperty(globalThis, name, descriptor);
      else delete globalThis[name];
    }
  });
  const calls = [];
  const events = [];
  const state = new Map([[QUOTA_STORAGE_KEY, JSON.stringify({ email: 'sample@example.invalid', key: 'test' })]]);
  use('localStorage', {
    getItem: name => state.get(name) ?? null,
    removeItem(name) {
      if (storageBlocked) throw new Error('storage disabled');
      state.delete(name);
    },
  });
  use('window', { dispatchEvent: event => events.push(event.type) });
  use('fetch', async (url, options) => {
    calls.push({ url, ...options });
    if (url === '/api/quota/disconnect') return disconnect();
    assert.equal(url, '/api/quota');
    if (refreshFails) return Response.json({ detail: 'Unavailable' }, { status: 503 });
    return Response.json({ mode: 'online', remaining: 3 });
  });
  return { calls, events };
}

test('disconnect clears only after server confirmation, then refreshes without saved credentials', async t => {
  const { calls, events } = browser(t, () => new Response(null, { status: 204 }));
  assert.equal(await disconnectQuota(), 'removed');
  assert.deepEqual(savedQuota(), { email: '', key: '' });
  assert.deepEqual(events, [QUOTA_CHANGED]);
  assert.equal((await fetchQuota()).remaining, 3);
  assert.deepEqual(calls, [
    { url: '/api/quota/disconnect', method: 'POST', headers: { 'X-Venus-Access': '1' } },
    { url: '/api/quota', cache: 'no-store', headers: {} },
  ]);
});

for (const [name, response] of [
  ['service error', () => new Response(null, { status: 503 })],
  ['offline', () => { throw new TypeError('Network failed'); }],
]) {
  test('disconnect preserves the saved key on ' + name, async t => {
    const { events, calls } = browser(t, response);
    assert.equal(await disconnectQuota(), 'disconnect-failed');
    assert.equal(calls.length, 1);
    assert.equal(savedQuota().key, 'test');
    assert.deepEqual(events, []);
  });
}

test('storage failure after server confirmation is distinguishable', async t => {
  const { events } = browser(t, () => new Response(), { storageBlocked: true });
  assert.equal(await disconnectQuota(), 'storage-failed');
  assert.equal(savedQuota().key, 'test');
  assert.deepEqual(events, []);
});

test('a failed quota refresh cannot restore removed credentials', async t => {
  const { events } = browser(t, () => new Response(), { refreshFails: true });
  assert.equal(await disconnectQuota(), 'removed');
  await assert.rejects(fetchQuota(), /Unavailable/);
  assert.deepEqual(quotaHeaders(), {});
  assert.deepEqual(events, [QUOTA_CHANGED]);
});
