import test from 'node:test';
import assert from 'node:assert/strict';
import { jobStatusMessage } from '../src/lib/jobStatusMessage.ts';

test('provider errors are distinct, bilingual and only apply to failed jobs', () => {
  for (const [message, text] of [
    ['Search provider rate limit reached. Retry later or choose another source.', /限流/],
    ['Search provider timed out. Retry later or choose another source.', /超时/],
    ['The search provider did not return a complete result. Please retry.', /未返回完整结果/],
  ]) {
    assert.match(jobStatusMessage('failed', message, true), text);
    assert.equal(jobStatusMessage('failed', message, false), message);
    assert.equal(jobStatusMessage('running', message, true), message);
    assert.doesNotMatch(jobStatusMessage('failed', message, true), /没有匹配/);
  }
});

test('unrelated tasks and unrecognized text retain the original message', () => {
  assert.equal(jobStatusMessage('failed', 'Missing field', true), 'Missing field');
  assert.equal(jobStatusMessage('failed', 'Search provider timed out. Extra', true), 'Search provider timed out. Extra');
  assert.equal(jobStatusMessage('failed', '__proto__', true), '__proto__');
});
