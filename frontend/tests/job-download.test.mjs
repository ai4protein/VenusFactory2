import test from 'node:test';
import assert from 'node:assert/strict';
import { jobFileBlob } from '../src/lib/jobDownload.ts';

test('download rejects expired jobs, proxy pages and incomplete result files', async () => {
  for (const format of ['csv', 'json', 'zip']) {
    const expired = Response.json({ detail: 'Result expired' }, { status: 410 });
    await assert.rejects(jobFileBlob(expired, format, 1), /Result expired/);
    await assert.rejects(jobFileBlob(new Response('<html>Proxy</html>'), format, 1), /incomplete/);
    await assert.rejects(jobFileBlob(Response.json({ error: 'Missing' }), format, 1), /incomplete/);
  }
  await assert.rejects(jobFileBlob(Response.json({ rows: [{id: 1}] }), 'csv', 2), /incomplete/);
  await assert.rejects(jobFileBlob(Response.json({}), 'csv', 1), /incomplete/);
});

test('download preserves raw results and exports the complete table beyond the preview', async () => {
  const rows = Array.from({ length: 45 }, (_, i) => ({ record: 'item ' + i, value: -i }));
  const raw = JSON.stringify({ rows, metadata: { unit: 'count' } }, null, 2);
  const file = await jobFileBlob(new Response(raw), 'json', rows.length);
  assert.equal(await file.text(), raw);
  const csv = await jobFileBlob(Response.json({rows}), 'csv', rows.length);
  const lines = (await csv.text()).split('\r\n');
  assert.equal(lines.length, 46);
  assert.equal(lines.at(-1), '"item 44","-44"');
  const trained = { model: { id: 'sample' } };
  const report = await jobFileBlob(Response.json(trained), 'json', 0);
  assert.deepEqual(JSON.parse(await report.text()), trained);
});

test('legacy output tables are included when the top-level rows array is empty', async () => {
  const data = { rows: [], outputs: { first: { rows: [{ value: 3 }] }, second: { rows: [{ value: 6 }] } } };
  const csv = await jobFileBlob(Response.json(data), 'csv', 1);
  const lines = (await csv.text()).split('\r\n');
  assert.deepEqual(lines, ['"result_output","value"', '"first","3"', '"second","6"']);
});
