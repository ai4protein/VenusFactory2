import test from 'node:test';
import { jobClient } from '../src/lib/jobs.ts';
import { submissionHint } from '../src/lib/responseError.ts';
import assert from 'node:assert/strict';
import { mergeJobUpdate, jobPollDelay, jobPageOffset } from '../src/lib/jobUpdates.ts';

test('completion updates the existing row and badge immediately and is idempotent', () => {
  const job = { id: 'a', status: 'running', title: 'ProSST-2048' };
  const page = { items: [job], active: 1, total: 1, offset: 0, limit: 10 };
  const done = { id: 'a', status: 'completed', progress: 100 };
  const next = mergeJobUpdate(page, done);
  assert.equal(next.items[0].status, 'completed');
  assert.equal(next.items[0].title, 'ProSST-2048');
  assert.equal(next.active, 0);
  assert.equal(mergeJobUpdate(next, done).active, 0);
  assert.equal(page.items[0].status, 'running');
});

test('unseen and different jobs do not overwrite the filtered list', () => {
  const page = { items: [{ id: 'a', status: 'running' }], active: 2 };
  assert.equal(mergeJobUpdate(page, { id: 'b', status: 'completed' }), page);
  assert.equal(mergeJobUpdate(undefined, { id: 'b' }), undefined);
});

test('active visible jobs refresh quickly and background tabs back off', () => {
  assert.equal(jobPollDelay(true, true, false), 1000);
  assert.equal(jobPollDelay(false, true, false), 3000);
  assert.ok(jobPollDelay(true, false, false) > 1000);
  assert.equal(jobPollDelay(true, true, true), 30000);
});

test('job-history pagination moves to the last valid page when active jobs finish', () => {
  assert.equal(jobPageOffset(10, 11, 10), 10);
  assert.equal(jobPageOffset(10, 10, 10), 0);
  assert.equal(jobPageOffset(30, 21, 10), 20);
  assert.equal(jobPageOffset(10, 0, 10), 0);
  assert.equal(jobPageOffset(0, 0, 10), 0);
});

test('custom job controls distinguish a rejected origin from an upstream error', async () => {
  const original = globalThis.fetch;
  const responses = [
    Response.json({}),
    Response.json({detail: 'Use this workspace to submit changes'}, {status: 403, headers: {'X-Venus-Error': 'workspace-origin'}}),
    new Response('<html>proxy</html>', {status: 502}),
  ];
  globalThis.fetch = async () => responses.shift();
  try {
    const client = jobClient('predict');
    await assert.rejects(client.control('test', 'cancel'), {message: submissionHint('origin')});
    await assert.rejects(client.control('test', 'retry'), /HTTP 502/);
  } finally {
    globalThis.fetch = original;
  }
});
