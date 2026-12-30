import { test } from 'node:test';
import assert from 'node:assert/strict';
import { HttpResponseError, readFailure } from '../src/lib/responseError.ts';
import { validateQuota } from '../src/lib/onlineQuota.ts';
import {
  getChatSession, getInsightsOverview, getInsightsMap, getInsightsToolCalls, getInsightsIpDistribution, getInsightsTokenUsage,
} from '../src/lib/api.ts';

test('classify a failed read by HTTP status even if the server returns localized details', () => {
  for (const [code, label] of [[401, 'denied'], [403, 'denied'], [404, 'missing'], [410, 'missing'], [503, 'unavailable']]) {
    const error = new HttpResponseError(code, '无法读取记录');
    assert.ok(error instanceof Error);
    assert.equal(readFailure(error), label);
  }
  assert.equal(readFailure(new Error('404 items in the queue')), 'unavailable');
  assert.equal(readFailure(new TypeError('offline')), 'unavailable');
});

test('a successful response belongs to the requested conversation before it can be displayed', async t => {
  const responses = [
    {}, { session_id: 'different', history: [] }, { session_id: 'record' },
    ...[null, {}, [null], [{ role: 'assistant', content: 1 }], [{ content: 'no role' }]]
      .map(history => ({ session_id: 'record', history })),
    { session_id: 'record', history: [], execution: { model_id: 'example' } },
    { session_id: 'record', history: [], active_run: {} },
    { session_id: 'record', history: [], status: {} },
    ...[{}, [null], [1], ['bad'], [[]]].map(tool_executions => ({ session_id: 'record', history: [], tool_executions })),
    { session_id: 'record', history: [] },
  ];
  t.mock.method(globalThis, 'fetch', async () => Response.json(responses.shift()));
  while (responses.length > 1) {
    await assert.rejects(getChatSession('record'), /Unexpected conversation/);
  }
  assert.equal((await getChatSession('record')).session_id, 'record');
});

test('quota validation never accepts proxy errors, malformed success or a rejected key', async t => {
  const credentials = { email: 'demo@example.invalid', key: 'fixture' };
  for (const [response, expected] of [
    [new Response(null, { status: 401 }), 'invalid'],
    [new Response(null, { status: 422 }), 'invalid'],
    [new Response(null, { status: 429 }), 'rate-limited'],
    [new Response(null, { status: 503 }), 'unavailable'],
    [new Response('<html>Offline</html>'), 'unavailable'],
    [Response.json({}), 'unavailable'],
    [Response.json({ enforced: true, remaining: '1', limit: 2 }), 'unavailable'],
    [null, 'unavailable'],
  ]) {
    const network = t.mock.method(globalThis, 'fetch', async (url, options) => {
      if (!response) throw new TypeError('offline');
      return response;
    });
    assert.deepEqual(await validateQuota(credentials), { status: expected });
    assert.equal(network.mock.callCount(), 1);
    const [url, options] = network.mock.calls[0].arguments;
    assert.equal(url, '/api/quota/validate');
    assert.equal(options.method, 'POST');
    assert.equal(options.headers['X-Venus-Access'], '1');
    assert.deepEqual(JSON.parse(options.body), credentials);
    network.mock.restore();
  }
  const quota = { mode: 'online', enforced: true, limit: 5, used: 5, remaining: 0 };
  t.mock.method(globalThis, 'fetch', async () => Response.json(quota));
  assert.deepEqual(await validateQuota(credentials), { status: 'ok', quota });
});

test('insights distinguish denied or invalid reads from a valid empty period', async t => {
  const responses = [
    new Response(null, { status: 403 }),
    Response.json({ data: {} }),
    Response.json({ data: { total_calls: 0, active_owners: 0, success_rate: 0, unique_ips: 0,
      input_tokens: 0, output_tokens: 0, total_tokens: 0, estimated_cost_usd: 0 } }),
    Response.json({ data: { rows: [null] } }),
  ];
  const network = t.mock.method(globalThis, 'fetch', async () => responses.shift() || Response.json({ data: { rows: [] } }));
  await assert.rejects(getInsightsOverview('start', 'end'), e => readFailure(e) === 'denied');
  await assert.rejects(getInsightsOverview('start', 'end'), /Invalid insights/);
  assert.equal((await getInsightsOverview('start', 'end')).data.total_calls, 0);
  await assert.rejects(getInsightsMap('start', 'end'), /Invalid insights/);
  for (const [get, path, key, value] of [
    [getInsightsMap, 'map'], [getInsightsToolCalls, 'tool-calls', 'group_by', 'day'],
    [getInsightsTokenUsage, 'token-usage', 'group_by', 'model'], [getInsightsIpDistribution, 'ip-distribution', 'level', 'country'],
  ]) {
    assert.deepEqual((await get('start +', 'end', value)).data.rows, []);
    const url = new URL(network.mock.calls.at(-1).arguments[0], 'http://localhost');
    assert.equal(url.pathname, '/api/settings/insights/' + path);
    assert.equal(url.searchParams.get('from'), 'start +');
    assert.equal(url.searchParams.get('to'), 'end');
    if (key) assert.equal(url.searchParams.get(key), value);
  }
});
