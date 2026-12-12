import assert from 'node:assert/strict';
import test from 'node:test';

import { watchJob, jobRetryDelay } from '../src/lib/jobProgress.ts';

const flush = () => new Promise(resolve => setImmediate(resolve));

test('an expired or inaccessible job does not keep requesting updates', async () => {
  for (const status of [400, 401, 403, 404, 410, 422]) {
    assert.equal(jobRetryDelay({ status }, 0), null);
  }
  const errors = [];
  const monitor = watchJob({
    read: async () => { throw Object.assign(new Error('Expired'), { status: 410 }); },
    update: () => assert.fail('missing job must not look complete'),
    error: (...args) => errors.push(args),
  });
  await flush();
  monitor.stop();
  assert.deepEqual(errors, [['Expired', true]]);
});

test('transient failures retry with bounded backoff', () => {
  for (const status of [undefined, 408, 425, 429, 500, 503]) {
    assert.deepEqual([0, 1, 2, 3, 100].map(n => jobRetryDelay({ status }, n)),
      [4000, 8000, 16000, 30000, 30000]);
  }
});

test('an old read cannot overwrite a cancellation or a successful retry', async () => {
  for (const next of [{ id: 'old', status: 'cancelled' }, { id: 'new', status: 'queued' }]) {
    let signal;
    const pending = Promise.withResolvers();
    const updates = [];
    const monitor = watchJob({
      read: request => { signal = request; return pending.promise; },
      update: item => updates.push(item),
      error: () => assert.fail('stale request error must not surface'),
    });
    monitor.pause();
    assert.equal(signal.aborted, true);
    monitor.apply(next);
    pending.resolve({ id: 'old', status: 'running' });
    await flush();
    monitor.stop();
    assert.deepEqual(updates, [next]);
  }
});

test('a closed drawer ignores late progress and controls', async () => {
  const pending = Promise.withResolvers();
  const updates = [];
  const monitor = watchJob({
    read: () => pending.promise,
    update: item => updates.push(item),
    error: message => updates.push(message),
  });
  monitor.stop();
  monitor.apply({ status: 'cancelled' });
  pending.reject(new Error('late error'));
  await flush();
  assert.deepEqual(updates, []);
});
