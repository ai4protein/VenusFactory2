import test from 'node:test';
import assert from 'node:assert/strict';
import { getAgentExecutionOptions } from '../src/lib/api.ts';

const catalog = {
  default: { harness: 'codex', model_id: 'fixture' }, shared_default_model: 'fixture',
  harnesses: [{ id: 'codex', label: 'Codex', ready: true, model_catalog: 'shared' }],
  models: [{ id: 'fixture', label: 'Fixture', model: 'fixture', provider: 'fixture', ready: true }],
  combinations: [{ harness: 'codex', model_id: 'fixture', ready: true, reasons: [] }],
};

test('a catalog outage can be retried without reloading the page or starting a model request', async t => {
  const requests = [];
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    requests.push([url, options]);
    return requests.length === 1 ? new Response('unavailable', { status: 503 }) : Response.json(catalog);
  });
  await assert.rejects(getAgentExecutionOptions(), /HTTP 503/);
  assert.deepEqual(await getAgentExecutionOptions(), catalog);
  assert.equal(requests.length, 2);
  assert.ok(requests.every(([url, options]) => url === '/api/chat/agent-execution-options' && options.cache === 'no-store'));
});

for (const bad of [null, {}, { ...catalog, default: null }, { ...catalog, models: [null] },
  { ...catalog, combinations: [{ ...catalog.combinations[0], ready: 'true' }] },
  { ...catalog, combinations: [{ ...catalog.combinations[0], reasons: null }] }]) {
  test(`malformed catalogs are recoverable: ${JSON.stringify(bad)}`, async t => {
    t.mock.method(globalThis, 'fetch', async () => Response.json(bad));
    await assert.rejects(getAgentExecutionOptions(), /Invalid model options/);
  });
}

test('an unconfigured installation and unavailable models remain valid catalog responses', async t => {
  const empty = { ...catalog, harnesses: [], models: [], combinations: [] };
  t.mock.method(globalThis, 'fetch', async () => Response.json(empty));
  assert.deepEqual(await getAgentExecutionOptions(), empty);
  const unavailable = structuredClone(catalog);
  unavailable.models[0].ready = false;
  unavailable.combinations[0] = { ...unavailable.combinations[0], ready: false, reasons: ['credential_missing'] };
  globalThis.fetch = async () => Response.json(unavailable);
  assert.deepEqual(await getAgentExecutionOptions(), unavailable);
});

function pendingFetch(t) {
  let observed;
  t.mock.method(globalThis, 'fetch', (_url, { signal }) => {
    observed = signal;
    return new Promise((_resolve, reject) => {
      if (signal.aborted) reject(signal.reason);
      else signal.addEventListener('abort', () => reject(signal.reason), { once: true });
    });
  });
  return () => observed;
}

test('leaving the page cancels the pending options request', async t => {
  const observed = pendingFetch(t), controller = new AbortController();
  const request = getAgentExecutionOptions(controller.signal);
  controller.abort();
  await assert.rejects(request, { name: 'AbortError' });
  assert.equal(observed().aborted, true);
});

test('an already cancelled load cannot start an active request', async t => {
  const observed = pendingFetch(t), controller = new AbortController();
  controller.abort();
  await assert.rejects(getAgentExecutionOptions(controller.signal), { name: 'AbortError' });
  assert.equal(observed().aborted, true);
});

test('a stalled options endpoint times out and the next load succeeds', async t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const observed = pendingFetch(t);
  const failure = assert.rejects(getAgentExecutionOptions(), { name: 'TimeoutError' });
  t.mock.timers.tick(15_000);
  await failure;
  assert.equal(observed().aborted, true);
  globalThis.fetch = async () => Response.json(catalog);
  assert.deepEqual(await getAgentExecutionOptions(), catalog);
});

test('only a provider pause allows a disabled online model to remain visible', async () => {
  const { modelAvailability, preferredModel, visibleExecutionModels, modelPause } = await import('../src/lib/researchUi.ts');
  const models = [{ id: 'first', free: true }, { id: 'other', free: true }, { id: 'off', free: true }];
  const pair = { harness: 'codex', model_id: 'first', ready: false, reasons: ['upstream_rate_limited'], retry_after: 42 };
  const choices = [pair, { ...pair, model_id: 'other', ready: true, reasons: [], retry_after: undefined },
    { ...pair, model_id: 'off', reasons: ['credential_unavailable', 'upstream_rate_limited'] }];
  assert.deepEqual(visibleExecutionModels(models, choices, 'codex', true).map(m => m.id), ['first', 'other']);
  assert.equal(modelAvailability(choices, 'codex', 'first', false).ready, false);
  assert.match(modelAvailability(choices, 'codex', 'first', true).label, /限流/);
  assert.match(modelAvailability(choices, 'codex', 'first', false).label, /rate limit/i);
  assert.equal(preferredModel(choices, models, 'codex', '', 'first'), 'other');
  assert.equal(modelPause(pair), 42);
  assert.equal(modelPause(choices[1]), 0);
  assert.equal(modelPause(choices[2]), 0);
  assert.equal(modelPause(undefined), 0);
  assert.equal(modelPause({...pair, retry_after: 0}), 0);
  assert.equal(modelPause({...pair, ready: true}), 0);
});

test('a blocked start does not open the daily quota dialog or forward upstream text', async () => {
  const { readResponseError, submissionHint, isSubmissionHint } = await import('../src/lib/responseError.ts');
  const error = Response.json({detail: {code: 'AGENT_MODEL_RATE_LIMIT', message: 'private upstream text'}}, {status: 429});
  const message = await readResponseError(error, () => { throw Error('daily quota handler'); });
  assert.equal(message, submissionHint('provider'));
  assert.ok(isSubmissionHint(message));
  assert.match(message, /provider/i);
  assert.doesNotMatch(message, /private/);
  const { agentFailureHint } = await import('../src/pages/chat/chatMessages.ts');
  assert.match(agentFailureHint('upstream_rate_limited', false), /provider.*retry/i);
  assert.match(agentFailureHint('upstream_rate_limited', true), /模型服务.*重试/);
  assert.doesNotMatch(agentFailureHint('upstream_rate_limited', true), /用户|每日/);
});

test('model options verify pause duration before scheduling any refresh', async t => {
  const body = structuredClone(catalog);
  const pair = body.combinations[0];
  Object.assign(pair, {ready: false, reasons: ['upstream_rate_limited'], retry_after: 38});
  t.mock.method(globalThis, 'fetch', async () => Response.json(body));
  assert.deepEqual(await getAgentExecutionOptions(), body);
  for (const invalid of [null, '2', -1, 0, 1.2, 3601]) {
    pair.retry_after = invalid;
    await assert.rejects(getAgentExecutionOptions(), /Invalid model options/);
  }
});
