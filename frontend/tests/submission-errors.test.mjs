import test from 'node:test';
import assert from 'node:assert/strict';
import { readResponseError, submissionHint } from '../src/lib/responseError.ts';
import { streamSSEFromPost } from '../src/lib/sse.ts';
import { chatMessages, friendlyErrorHint } from '../src/pages/chat/chatMessages.ts';

test('form errors show the invalid field without echoing the submitted value', async () => {
  const invalid = {detail: [{loc: ['body', 'files', 0], msg: 'Field required', input: 'PRIVATE_INPUT'}]};
  assert.equal(await readResponseError(Response.json(invalid, {status: 422})), 'files.0: Field required');
  assert.equal(await readResponseError(Response.json({detail: {message: 'This job is still running'}}, {status: 409})), 'This job is still running');
  assert.match(await readResponseError(new Response('<html>proxy</html>', {status: 502})), /HTTP 502/);
});

test('workspace, file and quota rejections keep distinct explanations', async () => {
  const denied = new Response(null, {status: 403, headers: {'X-Venus-Error': 'workspace-origin'}});
  assert.equal(friendlyErrorHint(await readResponseError(denied), chatMessages.en), submissionHint('origin'));
  assert.equal(friendlyErrorHint('Input file not found', chatMessages.en), chatMessages.en.errHintFile);
  const quota = {detail: {code: 'COMPUTE_DAILY_LIMIT_REACHED', message: 'No runs left'}};
  assert.equal(await readResponseError(Response.json(quota, {status:429}), payload => {
    assert.deepEqual(payload, quota); return 'Allowance exhausted';
  }), 'Allowance exhausted');
});

test('an HTML response or an empty event stream cannot acknowledge a chat submission', async () => {
  const original = globalThis.fetch;
  try {
    for (const [type, body] of [['text/html','<html>Workspace</html>'], ['text/event-stream',': heartbeat\n\n']]) {
      let requests = 0;
      globalThis.fetch = async () => { requests++; return new Response(body, {headers:{'Content-Type':type}}); };
      await assert.rejects(streamSSEFromPost('/api/test', {}, () => assert.fail('unexpected event')),
        error => friendlyErrorHint(error.message, chatMessages.en) === submissionHint('stream'));
      assert.equal(requests, 1);
    }
    globalThis.fetch = async () => Response.json({detail: 'Input file not found'}, {status: 404});
    await assert.rejects(streamSSEFromPost('/api/test', {}, () => {}), /Input file not found/);
  } finally { globalThis.fetch = original; }
});
