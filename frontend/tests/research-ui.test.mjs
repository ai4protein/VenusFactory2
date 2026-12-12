import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isFreeResearchModel, reportResumeModels, sessionMatches, availabilityReason, modelStopText, projectFileListing } from '../src/lib/researchUi.ts';

test('project file navigation distinguishes complete, previewed and bounded counts', () => {
  assert.deepEqual(projectFileListing({ file_count: 200, truncated: false, file_count_is_exact: true }, 200), { total: '200', partial: false });
  assert.deepEqual(projectFileListing({ file_count: 201, truncated: true, file_count_is_exact: true }, 200), { total: '201', partial: true });
  assert.deepEqual(projectFileListing({ file_count: 10001, truncated: true, file_count_is_exact: false }, 200), { total: '10001+', partial: true });
  assert.deepEqual(projectFileListing({ file_count: 201, truncated: false }, 200), { total: '201', partial: true });
  assert.deepEqual(projectFileListing({ file_count: 10001, truncated: true }, 200), { total: '10001+', partial: true });
});

test('use backend free-route admission without guessing from provider or model name', () => {
  assert.ok(isFreeResearchModel({ provider:'custom', model:'configured-model', free:true }));
  assert.equal(isFreeResearchModel({ provider:'dmx', model:'glm-4-flash', free:false }),false);
  assert.equal(isFreeResearchModel({ provider:'openrouter', model:'vendor/model:free' }),false);
});
test('search combines title and status, supports Chinese and multiple words', () => {
  assert.ok(sessionMatches('  enzyme COMPLETED ', 'Enzyme activity', 'completed'));
  assert.ok(sessionMatches('蛋白', '蛋白溶解度', 'idle'));
  assert.ok(sessionMatches('', 'New chat'));
  assert.equal(sessionMatches('missing', 'Enzyme activity'), false);
});
test('unavailable UI gives concise next steps', () => {
  assert.match(availabilityReason('adapter_pending',false),/Not available in Web/);
  assert.match(availabilityReason('web_interactions_pending',true),/Web 使用/);
  assert.match(availabilityReason('model_protocol_incompatible',true),/兼容模型/);
  assert.ok(availabilityReason(undefined,false));
});


test("model availability keeps missing keys disabled and switches to a compatible free model", async () => {
  const { modelAvailability, preferredModel } = await import("../src/lib/researchUi.ts");
  const choices = [
    { harness: "langgraph", model_id: "dmx", ready: true, reasons: [] },
    { harness: "codex", model_id: "dmx", ready: false, reasons: ["model_protocol_incompatible"] },
    { harness: "codex", model_id: "openrouter", ready: true, reasons: [] },
    { harness: "codex", model_id: "official", ready: false, reasons: ["credential_unavailable", "free_model_required"] },
  ];
  assert.equal(modelAvailability(choices, "codex", "official", true).label, "未配置 Key");
  assert.equal(modelAvailability(choices, "codex", "official", false).ready, false);
  const models = [{ id: "dmx", free: true }, { id: "openrouter", free: true }];
  assert.equal(preferredModel(choices, models, "codex", "dmx"), "openrouter");
  assert.equal(preferredModel(choices, models, "codex", "openrouter"), "openrouter");
});

test('Agent and Scientist never fall back to paid or unpriced models when switching harness', async () => {
  const { preferredModel } = await import('../src/lib/researchUi.ts');
  const models = [{ id: 'paid', free: false }, { id: 'unknown' }, { id: 'dmx', free: true }, { id: 'router', free: true }];
  for (const harness of ['codex', 'expert-codex', 'kimi-code', 'expert-kimi-code', 'deepseek-harness', 'expert-deepseek-harness']) {
    const pairs = models.map(m => ({ harness, model_id: m.id, ready: true, reasons: [] }));
    assert.equal(preferredModel(pairs, models, harness, 'retired', 'router'), 'router');
    assert.equal(preferredModel(pairs, models, harness, 'retired', 'paid'), 'dmx');
    assert.equal(preferredModel(pairs, models, harness, 'paid', 'router'), 'paid');
    const paidOnly = pairs.map(c => ({ ...c, ready: ['paid', 'unknown'].includes(c.model_id) }));
    assert.equal(preferredModel(paidOnly, models, harness, 'router', 'dmx'), '');
    assert.equal(preferredModel(paidOnly, models, harness, '', 'paid'), '');
    assert.equal(preferredModel(paidOnly, models, harness, 'paid', 'router'), 'paid');
  }
});

test('Researcher only replaces unavailable writers with explicitly free routes', async () => {
  const { preferredReadyModel } = await import('../src/lib/researchUi.ts');
  const paid = { id: 'paid', free: false };
  assert.equal(preferredReadyModel([paid, { id: 'free', free: true }], 'gone', 'gone'), 'free');
  assert.equal(preferredReadyModel([paid], 'gone', 'paid'), '');
  assert.equal(preferredReadyModel([paid], 'paid'), 'paid');
});

test('Scientist restores a ready draft pair without switching a valid choice or enabling a paid fallback', async () => {
  const { restoreScientistExecution } = await import('../src/lib/researchUi.ts');
  const harness = 'expert-deepseek-harness';
  const primary = { harness, model_id: 'glm' };
  const other = { harness, model_id: 'other-free' };
  const paid = { harness, model_id: 'paid' };
  const catalog = {
    default: primary,
    harnesses: [{ id: harness }],
    models: [{ id: 'glm', free: true }, { id: 'other-free', free: true }, { id: 'paid', free: false }],
    combinations: [paid, other, primary].map(pair => ({ ...pair, ready: true, reasons: [] })),
  };
  for (const model_id of ['', 'retired']) {
    assert.deepEqual(restoreScientistExecution({ harness, model_id }, catalog), primary);
  }
  assert.deepEqual(restoreScientistExecution({ harness: 'retired-harness', model_id: '' }, catalog), primary);
  assert.equal(restoreScientistExecution(other, catalog), other);
  assert.equal(restoreScientistExecution(paid, catalog), paid);
  const incomplete = { harness, model_id: '' };
  const paidOnly = { ...catalog, combinations: catalog.combinations.filter(c => c.model_id === 'paid') };
  assert.equal(restoreScientistExecution(incomplete, paidOnly), incomplete);
});

test('model menus keep model names and stable route IDs', async () => {
  const { modelName } = await import('../src/lib/researchUi.ts');
  assert.equal(modelName({ label: 'Unisound U2 Flash · DMXAPI Free' }), 'Unisound U2 Flash');
  assert.equal(modelName({ label: 'Google: Gemma 4 31B · OpenRouter Free' }), 'Gemma 4 31B');
  assert.equal(modelName({ model: 'vendor/model:free' }), 'model');
  assert.equal(modelName({ label: 'My protein assistant', model: 'custom-model' }), 'My protein assistant');
});
test('online hides unsupported pairs; local hides missing credentials without guessing provider keys', async () => {
  const { visibleExecutionModels } = await import('../src/lib/researchUi.ts');
  const models = ['ready', 'incompatible', 'missing', 'other'].map(id => ({ id }));
  const choices = [
    { harness: 'codex', model_id: 'ready', ready: true, reasons: [] },
    { harness: 'codex', model_id: 'incompatible', ready: false, reasons: ['model_protocol_incompatible'] },
    { harness: 'codex', model_id: 'missing', ready: false, reasons: ['credential_unavailable'] },
    { harness: 'kimi-code', model_id: 'other', ready: true, reasons: [] },
  ];
  assert.deepEqual(visibleExecutionModels(models, choices, 'codex', true).map(m => m.id), ['ready']);
  assert.deepEqual(visibleExecutionModels(models, choices, 'codex', false).map(m => m.id), ['ready', 'incompatible']);
  assert.deepEqual(visibleExecutionModels(models, [], 'codex', false), []);
});
test('connection notices are short and preserve actionable validation messages', async () => {
  const { connectionNotice } = await import('../src/lib/researchUi.ts');
  assert.equal(connectionNotice('TypeError: Failed to fetch', false), 'Connection lost. Please try again.');
  assert.equal(connectionNotice('Connection lost. Please reconnect and retry.', true), '连接已中断，请重试。');
  assert.equal(connectionNotice('Each file must be 10 MB or smaller.', false), 'Each file must be 10 MB or smaller.');
});


test('terminal provider failure shows the SC outcome and the specific run limit in either language', () => {
  const reason = { code: 'rate_limit', http_status: 429, cycle: 1, sc_review_recorded: false, limits_reached: ['max_cycles'] };
  const en = modelStopText(reason, 'en');
  assert.match(en.title, /rate limit.*HTTP 429/);
  assert.match(en.detail, /SC review was not completed/);
  assert.match(en.detail, /Run limits reached: iterations/);
  const zh = modelStopText(reason, 'zh');
  assert.match(zh.title, /HTTP 429/);
  assert.match(zh.detail, /SC.*未完成/);
  assert.match(zh.detail, /轮数/);
  assert.equal(modelStopText({ ...reason, cycle: 2, sc_review_recorded: true, limits_reached: [] }, 'en').detail, 'Iteration 2.');
});

test('renders only the gateway-attributed research role in the rate-limit notice', () => {
  const stop = { code: 'rate_limit', http_status: 429, cycle: 1, limits_reached: [], sc_review_recorded: false };
  assert.match(modelStopText({ ...stop, role: 'PI' }, 'en').detail, /The PI request was rate-limited/);
  assert.match(modelStopText({ ...stop, role: 'SC' }, 'zh').detail, /SC 的请求受到限流/);
  assert.doesNotMatch(modelStopText(stop, 'en').detail, /request was rate-limited/);
});

test('resuming a report offers ready free replacements for this job only', () => {
  const free = { id: 'new', ready: true, free: true };
  const models = [free, { id: 'paid', ready: true, free: false }, { id: 'old', ready: false, free: true }];
  const job = { id: 'one', model_id: 'old' };
  assert.deepEqual(reportResumeModels(models, job), { available: [free], canReuse: false, replacement: undefined });
  for (const choice of [{ jobId: 'two', modelId: 'new' }, { jobId: 'one', modelId: 'paid' }]) {
    assert.equal(reportResumeModels(models, job, choice).replacement, undefined);
  }
  assert.equal(reportResumeModels(models, job, { jobId: 'one', modelId: 'new' }).replacement, 'new');
  assert.equal(reportResumeModels(models, { ...job, model_id: 'new' }).canReuse, true);
  assert.equal(reportResumeModels(models, { ...job, model_id: 'new', reviewer_model_id: 'old' }).canReuse, false);
});

test('Scientist reports upload and goal submission failures from the service', async t => {
  const { uploadResearchInputs, createGoal } = await import('../src/lib/scienceGoals.ts');
  const originalFetch = globalThis.fetch;
  t.after(() => { globalThis.fetch = originalFetch; });
  const writes = [];
  globalThis.fetch = async (url, options) => {
    if (url === '/api/runtime-config') return Response.json({ mode: 'local' });
    writes.push([url, options.method]);
    if (url.endsWith('/uploads')) return new Response('<html>Gateway unavailable</html>', {
      status: 503, headers: { 'Content-Type': 'text/html' },
    });
    return Response.json({ detail: [{ loc: ['body', 'objective'], msg: 'Research goal is required' }] }, { status: 422 });
  };
  await assert.rejects(uploadResearchInputs('my-session', [new File(['notes'], 'notes.txt')]), /HTTP 503/);
  await assert.rejects(createGoal('my-session', { objective: '' }, 'request-id'), /objective: Research goal is required/);
  assert.deepEqual(writes, [
    ['/api/chat/sessions/my-session/science-goals/uploads', 'POST'],
    ['/api/chat/sessions/my-session/science-goals', 'POST'],
  ]);
});
