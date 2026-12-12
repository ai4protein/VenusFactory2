import test from 'node:test';
import assert from 'node:assert/strict';
import { adminApi } from '../src/lib/adminApi.ts';

test('admin login reports proxy and validation errors without leaking HTML or form values', async t => {
  const request = t.mock.method(globalThis, 'fetch');
  request.mock.mockImplementation(async () => new Response('<html>proxy</html>', { status: 502 }));
  await assert.rejects(adminApi('/login', 'POST', {}), /HTTP 502/);
  request.mock.mockImplementation(async () => new Response('<html>proxy</html>'));
  await assert.rejects(adminApi('/login', 'POST', {}), /invalid response/);
  request.mock.mockImplementation(async () => Response.json({
    detail: [{ loc: ['body', 'email'], msg: 'Invalid format', input: 'DO_NOT_DISPLAY' }],
  }, { status: 422 }));
  await assert.rejects(adminApi('/login', 'POST', {}), { message: 'email: Invalid format' });
  request.mock.mockImplementation(async () => Response.json({ id: 'valid' }));
  assert.deepEqual(await adminApi('/login', 'POST', {}), { id: 'valid' });
});

test('only a rejected authenticated operation expires the admin view, even for an HTML 401', async t => {
  const previous = globalThis.window;
  globalThis.window = new EventTarget();
  t.after(() => {
    if (previous === undefined) delete globalThis.window;
    else globalThis.window = previous;
  });
  let expired = 0;
  window.addEventListener('vf:admin-expired', () => expired++);
  t.mock.method(globalThis, 'fetch', async () => new Response('<html />', { status: 401 }));
  await assert.rejects(adminApi('/login', 'POST', {}), /HTTP 401/);
  assert.equal(expired, 0);
  await assert.rejects(adminApi('/me'), /HTTP 401/);
  assert.equal(expired, 1);
});
