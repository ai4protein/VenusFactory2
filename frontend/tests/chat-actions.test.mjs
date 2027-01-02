import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from 'typescript-compiler-api';
import { checkpointActions } from '../src/pages/chat/checkpointActions.ts';
import { watchChatSession } from '../src/pages/chat/useChatRecovery.ts';
import { chatModelRequest } from '../src/pages/chat/chatModelRequest.ts';
import { AgentDrafts } from '../src/lib/agentDrafts.ts';
import { matchesSubmittedTurn } from '../src/lib/pendingChatTurn.ts';
import { checkedSession } from '../src/lib/api.ts';
import { ChatAttachmentUploads } from '../src/lib/chatAttachmentUploads.ts';
import { sessionsForMode } from '../src/lib/chatSessions.ts';
import { runChatStreamAction, runChatUpdateAction, cancelChatStreamAction } from '../src/lib/chatActions.ts';
import { streamSSEFromPost } from '../src/lib/sse.ts';

function deferred() {
  let resolve, reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}
function streamFixture(request) {
  const stream = { current: null }, trace = [];
  const view = { active: true };
  const action = {
    stream, current: () => view.active, request,
    onStart: () => trace.push('start'), onEvent: event => trace.push(event.event),
    onError: error => trace.push(error.message), onFinish: () => trace.push('finish'),
    onSuccess: () => trace.push('success'),
  };
  return { action, stream, trace, view };
}

test('a streamed response keeps session authentication and clears its own busy state', async () => {
  const fetchBefore = globalThis.fetch;
  const requests = [];
  globalThis.fetch = async (url, init) => {
    requests.push({ url, init });
    return new Response('event: state\ndata: {}\n\nevent: done\ndata: {}\n\n', {headers:{'Content-Type':'text/event-stream'}});
  };
  try {
    const f = streamFixture((signal, onEvent) => streamSSEFromPost('/session/one/response', { answer: 'continue' }, onEvent, signal, { 'X-Session-Token': 'test-owner' }));
    assert.equal(await runChatStreamAction(f.action), true);
    assert.deepEqual(f.trace, ['start', 'state', 'done', 'success', 'finish']);
    assert.equal(f.stream.current, null);
    assert.equal(requests.length, 1);
    assert.equal(requests[0].init.headers['X-Session-Token'], 'test-owner');
    assert.ok(requests[0].init.headers['Idempotency-Key']);
    assert.deepEqual(JSON.parse(requests[0].init.body), { answer: 'continue' });
  } finally { globalThis.fetch = fetchBefore; }
});

test('an error SSE frame followed by done does not accept an interaction', async () => {
  const fetchBefore = globalThis.fetch;
  globalThis.fetch = async () => new Response('event: error\ndata: {"message":"answer expired"}\n\nevent: done\ndata: {}\n\n', {headers:{'Content-Type':'text/event-stream'}});
  try {
    const f = streamFixture((signal, onEvent) => streamSSEFromPost('/response', {}, onEvent, signal));
    assert.equal(await runChatStreamAction(f.action), false);
    assert.deepEqual(f.trace, ['start', 'error', 'done', 'finish']);
  } finally { globalThis.fetch = fetchBefore; }
});

test('double submission before React updates makes only one request', async () => {
  const wait = deferred(); let requests = 0;
  const f = streamFixture(() => { requests++; return wait.promise; });
  const first = runChatStreamAction(f.action);
  assert.equal(await runChatStreamAction(f.action), false);
  assert.equal(requests, 1);
  wait.resolve();
  assert.equal(await first, true);
  assert.equal(f.stream.current, null);
});

for (const failure of [false, true]) {
  test(`late ${failure ? 'errors' : 'events'} from a detached stream cannot change a new session`, async () => {
    const wait = deferred(); let emit;
    const f = streamFixture((_signal, callback) => { emit = callback; return wait.promise; });
    const old = runChatStreamAction(f.action);
    const newController = new AbortController();
    f.view.active = false; f.stream.current = newController;
    emit({ event: 'state', data: '{"session_id":"old"}' });
    if (failure) wait.reject(new Error('old connection lost')); else wait.resolve();
    assert.equal(await old, false);
    assert.deepEqual(f.trace, ['start']);
    assert.equal(f.stream.current, newController);
    assert.equal(newController.signal.aborted, false);
  });
}

test('aborting the active stream releases it without a misleading error notice', async () => {
  const f = streamFixture(signal => new Promise((_resolve, reject) => signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))));
  const action = runChatStreamAction(f.action);
  f.stream.current.abort();
  assert.equal(await action, false);
  assert.deepEqual(f.trace, ['start', 'finish']);
  assert.equal(f.stream.current, null);
});

test('current request failures release the stream and retain the error', async () => {
  const f = streamFixture(async () => { throw new Error('connection lost'); });
  assert.equal(await runChatStreamAction(f.action), false);
  assert.deepEqual(f.trace, ['start', 'connection lost', 'finish']);
  assert.equal(f.stream.current, null);
});

test('late iteration acknowledgments cannot apply an old plan or report an old error', async () => {
  for (const failure of [false, true]) {
    const wait = deferred(), updates = []; let current = true;
    const pending = runChatUpdateAction({ current: () => current, request: () => wait.promise,
      onSuccess: result => updates.push(result), onError: error => updates.push(error) });
    current = false;
    if (failure) wait.reject(new Error('old plan failed')); else wait.resolve({ plan: ['old plan'] });
    assert.equal(await pending, false);
    assert.deepEqual(updates, []);
  }
});

// Exercise the actual page handlers with their normal dependencies replaced by
// deferred requests. This covers navigation during the HTTP acknowledgment gap.
const pageText = readFileSync(new URL('../src/pages/ChatPage.tsx', import.meta.url), 'utf8');
const pageSource = ts.createSourceFile('ChatPage.tsx', pageText, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
function pageHandler(name, bindings) {
  let declaration;
  function visit(node) {
    if (ts.isFunctionDeclaration(node) && node.name?.text === name) declaration = node;
    if (ts.isVariableDeclaration(node) && node.name?.text === name && ts.isArrowFunction(node.initializer)) declaration = node;
    ts.forEachChild(node, visit);
  }
  visit(pageSource);
  assert.ok(declaration, `Missing page handler ${name}`);
  const definition = `${ts.isVariableDeclaration(declaration) ? 'const ' : ''}${declaration.getText(pageSource)};`;
  const code = ts.transpileModule(definition, { compilerOptions: { target: ts.ScriptTarget.ES2020 } }).outputText;
  return new Function(...Object.keys(bindings), `${code}; return ${name};`)(...Object.values(bindings));
}
test('a slow history load respects the selected view, draft and pending first turn', async () => {
  for (const state of ['report', 'topic', 'typing', 'sending', 'unmounted', 'empty', 'restore']) {
    const history = deferred();
    const visibleModeRef = { current: null }, viewMounted = { current: true };
    const sessionLoad = { current: { revision: 0, target: '', pending: false } };
    const runningRef = { current: false }, draftInProgress = { current: false };
    const actions = [];
    const bootstrap = pageHandler('bootstrapSession', {
      activeModeRef: { current: 'science_agent' }, visibleModeRef, viewMounted,
      sessionLoad, runningRef, draftInProgress, modeChoiceRevision: { current: 0 },
      sessionCreation: { current: null }, addingFilesRef: { current: false },
      setError() {}, refreshChatQuota: async () => ({ mode: 'local' }),
      fetchSessions: () => history.promise,
      sessionStorage: { getItem: () => null }, activeSessionStorageKey: () => 'id',
      LEGACY_SESSION_STORAGE_KEY: 'old', sessionCandidates: rows => rows.map(row => row.session_id),
      createAndActivateSession: () => actions.push('new'),
      refreshCurrentSession: async id => { actions.push(id); },
    });
    const ready = bootstrap();
    if (state === 'report') visibleModeRef.current = 'researcher';
    if (state === 'topic') sessionLoad.current.revision++;
    if (state === 'typing') draftInProgress.current = true;
    if (state === 'sending') runningRef.current = true;
    if (state === 'unmounted') viewMounted.current = false;
    history.resolve(['empty', 'report', 'sending'].includes(state) ? [] : [{ session_id: 'previous' }]);
    await ready;
    assert.deepEqual(actions, state === 'empty' ? ['new'] : state === 'restore' ? ['previous'] : [], state);
  }
});

test('a late Scientist session can finish its submission without claiming the next draft', async () => {
  const first = deferred(), second = deferred(), responses = [first, second];
  const calls = [];
  const sessionCreation = { current: null }, sessionLoad = { current: { target: '', revision: 1 } };
  const view = { sessionId: '', sessionLoad, activeModeRef: { current: 'science_expert' },
    visibleModeRef: { current: 'scientist' }, viewMounted: { current: true } };
  const ensure = pageHandler('ensureGoalSession', {
    ...view, sessionCreation, currentSessionView: pageHandler('currentSessionView', view),
    createChatSession: () => responses.shift().promise,
    moveResearchDraft: (_, key) => calls.push(key), rememberActiveSession: (_, sid) => calls.push(sid),
    setSessionId: sid => calls.push(sid), syncSessionUrl: sid => calls.push(sid),
  });
  const old = ensure();
  sessionLoad.current.revision++;
  const next = ensure();
  first.resolve({ session_id: 'old' });
  assert.equal(await old, 'old');
  assert.deepEqual(calls, []);
  const repeat = ensure();
  second.resolve({ session_id: 'new' });
  assert.deepEqual(await Promise.all([next, repeat]), ['new', 'new']);
  assert.deepEqual(calls, ['scientist:new', 'new', 'new', 'new']);
  assert.equal(sessionCreation.current, null);
});

function pageFixture() {
  const sessionLoad = { current: { target: 'first', revision: 1, pending: false } };
  const activeModeRef = { current: 'science_agent' }, visibleModeRef = { current: 'agent' };
  const viewMounted = { current: true };
  const currentSessionView = pageHandler('currentSessionView', { sessionId: 'first', sessionLoad, activeModeRef, visibleModeRef, viewMounted });
  const controller = new AbortController(), abortRef = { current: controller };
  const updates = [], refreshes = [], timers = [];
  const bindings = {
    sessionId: 'first', agentWorking: false, abortRef, currentSessionView, sessionLoad,
    beginSessionTurn: pageHandler('beginSessionTurn', { sessionId: 'first', sessionLoad, invalidateChatSessionRead: () => {} }),
    runChatUpdateAction, cancelChatStreamAction,
    setError: value => updates.push(['error', value]),
    setRunning: value => updates.push(['running', value]),
    refreshCurrentSession: async (...args) => refreshes.push(args),
    setTimeout: callback => timers.push(callback), t: { errStopRun: 'stop failed', errIteration: 'iteration failed' },
  };
  const navigate = (mode = 'science_agent') => {
    sessionLoad.current = { target: 'second', revision: 2, pending: false };
    activeModeRef.current = mode;
    visibleModeRef.current = mode === 'researcher' ? 'researcher' : mode === 'science_expert' ? 'scientist' : 'agent';
  };
  return { bindings, controller, abortRef, updates, refreshes, timers, navigate, viewMounted, activeModeRef };
}

for (const mode of ['science_agent', 'science_expert', 'researcher']) {
  test(`stopping an old conversation cannot abort a newly opened ${mode} stream`, async () => {
    const f = pageFixture(), wait = deferred(), cancelled = [];
    const stop = pageHandler('abortRun', { ...f.bindings, cancelChatSession: sid => { cancelled.push(sid); return wait.promise; } });
    const pending = stop();
    f.navigate(mode);
    const newController = new AbortController(); f.abortRef.current = newController;
    wait.resolve(); await pending;
    assert.deepEqual(cancelled, ['first']);
    assert.equal(f.controller.signal.aborted, true);
    assert.equal(newController.signal.aborted, false);
    assert.deepEqual(f.updates, []);
    assert.deepEqual(f.refreshes, []);
    assert.deepEqual(f.timers, []);
  });
}

test('the delayed stop refresh cannot reopen a conversation after navigation', async () => {
  const f = pageFixture();
  const stop = pageHandler('abortRun', { ...f.bindings, cancelChatSession: async () => {} });
  await stop();
  assert.equal(f.controller.signal.aborted, true);
  assert.equal(f.timers.length, 1);
  f.abortRef.current = null;
  f.navigate(); f.timers[0]();
  assert.deepEqual(f.refreshes, []);
});

test('a failed cancellation preserves the live stream and shows a retryable notice', async () => {
  const f = pageFixture();
  const stop = pageHandler('abortRun', { ...f.bindings, cancelChatSession: async () => { throw new Error('temporarily unavailable'); } });
  await stop();
  assert.equal(f.controller.signal.aborted, false);
  assert.deepEqual(f.updates, [['error', 'temporarily unavailable']]);
  assert.deepEqual(f.timers, []);
});

test('iteration updates revalidate only the original visible session', async () => {
  for (const navigate of [false, true]) {
    const f = pageFixture(), wait = deferred(), submitted = [];
    f.abortRef.current = null;
    const iterate = pageHandler('handleIterationDecision', { ...f.bindings,
      iterationDecide: (sid, action) => { submitted.push([sid, action]); return wait.promise; } });
    const pending = iterate('modify_plan');
    if (navigate) f.navigate('science_expert');
    wait.resolve({ status: 'waiting_for_plan_confirmation', plan: ['old plan'] });
    await pending;
    assert.deepEqual(submitted, [['first', 'modify_plan']]);
    assert.deepEqual(f.refreshes, navigate ? [] : [['first', { syncComposer: false }]]);
  }
});


test('all response handlers preserve their endpoint, payload, notices and result contract', async () => {
  const answers = [{ question: 'which assay?', answer: 'solubility' }];
  const plan = [{ title: 'Fit a baseline' }];
  const cases = [
    ['retryLastMessage', [], '/api/chat/sessions/first/messages/retry/stream', {}, 'retry'],
    ['submitClarification', [answers], '/api/chat/sessions/first/clarification/respond/stream', { answers }, 'clarification'],
    ['submitInteraction', [{ id: 'interaction-1', answers }], '/api/chat/sessions/first/interactions/respond/stream', { id: 'interaction-1', answers }, 'ask', true],
    ['submitAskUser', [answers], '/api/chat/sessions/first/ask-user/respond/stream', { answers }, 'ask'],
    ['submitApproval', [{ decision: 'approved', selected_label: 'allow', feedback: 'one run' }], '/api/chat/sessions/first/approval/decide/stream', { decision: 'approved', selected_label: 'allow', feedback: 'one run' }, 'approval'],
    ['confirmPlan', [plan, false], '/api/chat/sessions/first/plan/confirm/stream', { plan, auto_execute: false }, 'plan'],
    ['handleStepDecision', ['abort'], '/api/chat/sessions/first/step/decide/stream', { action: 'abort' }, 'step'],
    ['handleSubReportDecision', ['rewrite', 'add evidence'], '/api/chat/sessions/first/sub-report/decide/stream', { action: 'rewrite', comment: 'add evidence' }, 'subreport'],
  ];
  for (const [name, input, endpoint, body, error, refresh] of cases) {
    const calls = [], notices = []; let quotas = 0;
    const bindings = {
      sessionId: 'first', agentWorking: false, running: false,
      snapshot: { history: [{ role: 'user', content: 'goal' }] },
      submitSessionAction: async (...args) => { calls.push(args); return false; },
      setError: () => {}, onNotice: text => notices.push(text),
      refreshChatQuota: async () => { quotas++; },
      t: { errRetryMsg: 'retry', errClarification: 'clarification', errAskUser: 'ask', errApproval: 'approval',
        errConfirmPlan: 'plan', errStepDecision: 'step', errSubReport: 'subreport',
        noticeAskUserSubmitted: 'submitted', noticeApprovalApproved: 'approved' },
    };
    const action = name === 'retryLastMessage' ? pageHandler(name, bindings) : checkpointActions(bindings)[name];
    const result = await action(...input);
    assert.deepEqual(calls, [[endpoint, body, error, ...(refresh ? [true] : [])]], name);
    assert.equal(quotas, name === 'retryLastMessage' ? 1 : 0, name);
    if (name === 'submitAskUser') assert.deepEqual(notices, ['submitted']);
    if (name === 'submitApproval') assert.deepEqual(notices, ['approved']);
    if (name === 'handleSubReportDecision') assert.equal(result, false);
  }
});


test('checkpoint responses cannot submit twice while busy or submit without a session', async () => {
  for (const sessionId of ['first', '']) {
    const blocked = checkpointActions({
      sessionId, running: Boolean(sessionId), agentWorking: Boolean(sessionId),
      submitSessionAction: () => assert.fail('unexpected request'),
      onNotice: () => assert.fail('unexpected notice'),
    });
    for (const [name, submit] of Object.entries(blocked)) {
      const result = await submit();
      assert.equal(result, name === 'handleSubReportDecision' ? false : undefined);
    }
  }
});

test('leaving Chat prevents a late iteration response from reconnecting a detached reader', async () => {
  const f = pageFixture(), wait = deferred();
  f.abortRef.current = null;
  const iterate = pageHandler('handleIterationDecision', { ...f.bindings, iterationDecide: () => wait.promise });
  const pending = iterate('continue');
  f.viewMounted.current = false;
  wait.resolve({ status: 'running' }); await pending;
  assert.deepEqual(f.refreshes, []);
  assert.deepEqual(f.updates, [['error', '']]);
});

test('browser history restoration detaches the frozen reader before rejoining', async context => {
  const oldWindow = globalThis.window, oldDocument = globalThis.document;
  context.after(() => {
    if (oldWindow === undefined) delete globalThis.window;
    else globalThis.window = oldWindow;
    if (oldDocument === undefined) delete globalThis.document;
    else globalThis.document = oldDocument;
  });
  for (const persisted of [true, false]) {
    let tick, stopped = 0;
    const f = pageFixture(), pulls = [];
    globalThis.window = Object.assign(new EventTarget(), {
      setInterval: fn => { tick = fn; return 1; },
      clearInterval: id => { assert.equal(id, 1); tick = null; },
    });
    globalThis.document = Object.assign(new EventTarget(), { visibilityState: 'visible' });
    const close = watchChatSession({
      ...f.bindings, runningRef: { current: true }, snapshotRef: { current: null },
      stopStream: () => { stopped++; },
      refreshCurrentSession: async (...args) => { pulls.push([args, f.controller.signal.aborted]); },
    });
    window.dispatchEvent(new Event('focus'));
    document.dispatchEvent(new Event('visibilitychange'));
    tick();
    assert.deepEqual(pulls, []);
    window.dispatchEvent(Object.assign(new Event('pageshow'), { persisted }));
    assert.equal(f.controller.signal.aborted, persisted);
    assert.equal(f.abortRef.current, persisted ? null : f.controller);
    assert.equal(stopped, Number(persisted));
    assert.deepEqual(pulls, persisted ? [[['first', { syncComposer: false }], true]] : []);
    await new Promise(resolve => setImmediate(resolve));
    close();
    assert.equal(tick, null);
    window.dispatchEvent(new Event('focus'));
    document.dispatchEvent(new Event('visibilitychange'));
    window.dispatchEvent(new Event('pageshow'));
    assert.equal(pulls.length, Number(persisted));
  }
});

test('a late disconnect recovers after a long idle session without polling terminal states', async context => {
  const oldWindow = globalThis.window, oldDocument = globalThis.document;
  context.after(() => {
    if (oldWindow === undefined) delete globalThis.window;
    else globalThis.window = oldWindow;
    if (oldDocument === undefined) delete globalThis.document;
    else globalThis.document = oldDocument;
  });
  let tick, reads = 0;
  globalThis.window = Object.assign(new EventTarget(), {
    setInterval: fn => { tick = fn; return 1; },
    clearInterval: () => { tick = null; },
  });
  globalThis.document = Object.assign(new EventTarget(), { visibilityState: 'visible' });
  const f = pageFixture();
  const snapshotRef = { current: { status: 'completed', history: [] } };
  f.abortRef.current = null;
  const close = watchChatSession({
    ...f.bindings, runningRef: { current: false }, snapshotRef,
    refreshCurrentSession: async () => { reads++; },
  });
  try {
    const settle = () => new Promise(resolve => setImmediate(resolve));
    await settle();
    for (const status of ['completed', 'cancelled', 'failed', 'interrupted', 'paused', 'done', 'waiting_for_input']) {
      snapshotRef.current = { status, history: [{ role: 'user', content: 'analyzing your request' }] };
      tick?.(); await settle();
    }
    assert.equal(reads, 1, 'no idle requests');
    snapshotRef.current = { status: 'running', history: [] };
    f.abortRef.current = f.controller;
    tick?.(); await settle();
    assert.equal(reads, 1);
    f.abortRef.current = null;
    tick?.(); tick?.(); await settle();
    assert.equal(reads, 2, 'recover the detached reader once');
    snapshotRef.current = null;
    f.abortRef.current = f.controller;
    tick(); await settle();
    assert.equal(reads, 2);
    f.abortRef.current = null;
    for (let i = 0; i < 4; i++) { tick(); await settle(); }
    assert.equal(reads, 4, 'bounded recovery if the first turn never emitted a state');
  } finally { close(); }
});

test('an old background read cannot replace a new stream or clear its session on error', async () => {
  for (const fails of [false, true]) {
    const f = pageFixture(), pending = deferred();
    f.abortRef.current = null;
    const changed = [];
    const refresh = pageHandler('refreshCurrentSession', {
      ...f.bindings, activeModeRef: f.activeModeRef, sessionLoad: { current: { target: 'first', revision: 1, pending: false } },
      modeChoiceRevision: { current: 0 }, getChatSession: () => pending.promise, sanitizeChatSnapshot: s => s,
      setSnapshot: s => changed.push(s), setSessionId: () => {}, stopStream: () => changed.push('stop'),
      sessionPreviews: { current: { remember() {}, forget() {} } },
      snapshotRef: { current: null }, routeSessionId: 'first', setSessions() {}, rememberActiveSession() {},
    });
    const read = refresh('first', { syncComposer: false });
    f.abortRef.current = f.controller;
    if (fails) pending.reject(new Error('404'));
    else pending.resolve({session_id: 'first', status: 'completed', history: []});
    await read;
    assert.deepEqual(changed, []);
  }
});

test('harness selection and local model credentials stay scoped to their own request', () => {
  const execution = { harness: 'codex', model_id: 'example:free' };
  const custom = { id: 'my-model', modelName: 'custom', apiKey: 'fixture', baseUrl: 'https://example.invalid/v1' };
  const options = {
    chatMode: 'science_agent', agentExecution: execution, selectedCustomModel: custom,
    isLocalMode: true, selectedModel: custom.id, expertModelId: 'pinned',
  };
  assert.deepEqual(chatModelRequest(options), {
    execution, model: undefined, engine: undefined, chat_mode: 'science_agent',
    custom_model_id: '', custom_model_config: undefined,
  });
  const local = chatModelRequest({ ...options, chatMode: 'science_expert' });
  assert.equal(local.execution, undefined);
  assert.equal(local.custom_model_id, custom.id);
  assert.deepEqual(local.custom_model_config, {
    model_name: custom.modelName, api_key: custom.apiKey, base_url: custom.baseUrl,
  });
  const online = { ...options, isLocalMode: false, agentExecution: null };
  assert.equal(chatModelRequest(online).model, 'kimi-code');
  const pinned = chatModelRequest({ ...online, chatMode: 'science_expert' });
  assert.equal(pinned.model, 'pinned');
  assert.equal(pinned.custom_model_config, undefined);
  assert.equal(pinned.custom_model_id, '');
});

function deleteFixture(remove, refresh, open) {
  const f = pageFixture();
  let rows = [ { session_id: 'first', chat_mode: 'science_agent' },
    { session_id: 'scientist', chat_mode: 'science_expert' }, { session_id: 'next', chat_mode: 'science_agent' } ];
  const forgotten = [], drafts = [];
  const handler = pageHandler('deleteAndSelectNextSession', { ...f.bindings,
    researcherMode: false, running: false, sessions: rows, activeModeRef: f.activeModeRef,
    refreshCurrentSession: open || f.bindings.refreshCurrentSession,
    deleteChatSession: remove, fetchSessions: refresh || (async () => rows), sessionsForMode,
    agentDrafts: new AgentDrafts(),
    sessionPreviews: { current: { forget: id => forgotten.push(id) } },
    setSessions: update => { rows = update(rows); },
    createAndActivateSession: (...args) => drafts.push(args),
    t: { errDeleteSession: 'delete failed' },
  });
  return { ...f, handler, forgotten, drafts, get rows() { return rows; } };
}

for (const mode of ['science_agent', 'science_expert', 'researcher']) {
  test(`a delayed deletion cannot navigate away from a newly selected ${mode} conversation`, async () => {
    const wait = deferred(), removed = [];
    const f = deleteFixture(id => { removed.push(id); return wait.promise; });
    const result = f.handler('first');
    f.navigate(mode);
    wait.resolve();
    assert.equal(await result, true);
    assert.deepEqual(removed, ['first']);
    assert.deepEqual(f.forgotten, ['first']);
    assert.equal(f.rows.some(row => row.session_id === 'first'), false);
    assert.deepEqual(f.refreshes, []);
    assert.deepEqual(f.drafts, []);
  });
}

test('navigation after deletion but before history refresh cannot select another session', async () => {
  const refresh = deferred();
  const f = deleteFixture(async () => {}, () => refresh.promise);
  const result = f.handler('first');
  await Promise.resolve();
  assert.equal(f.rows.some(row => row.session_id === 'first'), false);
  f.navigate();
  refresh.resolve([{ session_id: 'next', chat_mode: 'science_agent' }]);
  assert.equal(await result, true);
  assert.deepEqual(f.refreshes, []);
});

test('deleting the visible chat selects only the next conversation in its own mode', async () => {
  const f = deleteFixture(async () => {});
  assert.equal(await f.handler('first'), true);
  assert.deepEqual(f.refreshes, [['next']]);
  assert.deepEqual(f.drafts, []);
});

test('a successful deletion stays removed when the subsequent history request fails', async () => {
  const f = deleteFixture(async () => {}, async () => { throw new Error('offline'); });
  assert.equal(await f.handler('first'), true);
  assert.equal(f.rows.some(row => row.session_id === 'first'), false);
  assert.deepEqual(f.refreshes, [['next']]);
});

test('failed deletion retains the conversation and reports only to its original view', async () => {
  for (const moved of [false, true]) {
    const wait = deferred();
    const f = deleteFixture(() => wait.promise);
    const result = f.handler('first');
    if (moved) f.navigate();
    wait.reject(new Error('permission denied'));
    assert.equal(await result, false);
    assert.equal(f.rows.some(row => row.session_id === 'first'), true);
    assert.deepEqual(f.updates, moved ? [['error', '']] : [['error', ''], ['error', 'permission denied']]);
  }
});

test('deletion remains successful if the next conversation cannot be loaded', async () => {
  const f = deleteFixture(async () => {}, undefined, async () => { throw new Error('session unavailable'); });
  assert.equal(await f.handler('first'), true);
  assert.equal(f.rows.some(row => row.session_id === 'first'), false);
});

test('deleting the final conversation in a mode opens a draft without selecting another mode', async () => {
  const f = deleteFixture(async () => {}, async () => [{ session_id: 'scientist', chat_mode: 'science_expert' }]);
  assert.equal(await f.handler('first'), true);
  assert.deepEqual(f.drafts, [[true, false]]);
  assert.deepEqual(f.refreshes, []);
});

test('retrying a rejected attached message reuses its uploaded path and releases it once accepted', async () => {
  const source = new File(['test'], 'notes.txt');
  const uploadCalls = [], turns = [], errors = [];
  const state = { files: [source], message: 'read notes' };
  const memo = new ChatAttachmentUploads();
  const noop = () => {};
  const kept = { session_id: 'first', history: [{ role: 'user', content: 'previous' }] };
  const reads = [];
  const bindings = {
    sessionId: 'first', routeSessionId: 'first', snapshot: kept, snapshotRef: { current: kept },
    sessionLoad: { current: { target: 'first', revision: 1, pending: false } }, abortRef: { current: null },
    addingFilesRef: { current: false }, runningRef: { current: false }, isWaitingForInteraction: false,
    goalRunning: false, agentWorking: false, chatMode: 'science_agent', agentBlockedReason: '',
    workspaceFiles: [], lang: 'en', t: {},
    getModelRequest: () => chatModelRequest({ chatMode: 'science_agent', agentExecution: null, isLocalMode: false }),
    browserUuid: () => crypto.randomUUID(), attachmentUploads: memo, setError: error => errors.push(error),
    unconfirmedTurn: { current: null }, matchesSubmittedTurn, invalidateChatSessionRead: noop,
    isRunActive: () => false, refreshCurrentSession: async id => { reads.push(id); },
    setFiles: value => { state.files = typeof value === 'function' ? value(state.files) : value; },
    setMessage: value => { state.message = typeof value === 'function' ? value(state.message) : value; },
    setPendingTurn: noop, setRunning: noop, setStartingTurn: noop,
    setWorkspaceFiles: noop, setSessions: noop, onHistoryActivity: noop, submissionHistoryRow: noop,
    abbreviateSessionTitle: text => text, hasAcceptedTurn: history => history.some(m => m.content === 'read notes'),
    getChatSessionAuthHeaders: () => ({}), fetchSessions: async () => [],
    handleStreamEvent: frame => checkedSession(JSON.parse(frame.data), 'first'),
    stopStream: noop, refreshChatQuota: async () => {},
    uploadFiles: async (id, files) => {
      uploadCalls.push([id, ...files.map(file => file.name)]);
      return { files: files.map(file => ({ path: id + '/' + uploadCalls.length + '_' + file.name })) };
    },
    streamSSEFromPost: async (_url, body, emit) => {
      assert.equal(body.model, 'kimi-code');
      assert.equal(body.chat_mode, 'science_agent');
      turns.push(body.attachment_paths);
      if (turns.length === 1) throw new Error('403 Forbidden');
      emit({ event: 'state', data: JSON.stringify({ session_id: 'first', history: [...kept.history, { role: 'user', content: 'read notes' }] }) });
    },
  };
  bindings.beginSessionTurn = pageHandler('beginSessionTurn', { ...bindings, invalidateChatSessionRead: noop });
  const submit = () => pageHandler('sendMessage', { ...bindings, ...state })();
  await submit();
  assert.deepEqual(state, { files: [source], message: 'read notes' });
  assert.ok(errors.includes('403 Forbidden'));
  await submit();
  assert.deepEqual(reads, ['first']);
  assert.deepEqual(turns, [['first/1_notes.txt'], ['first/1_notes.txt']]);
  assert.deepEqual(uploadCalls, [['first', 'notes.txt']]);
  assert.deepEqual(state, { files: [], message: '' });
  assert.deepEqual(await memo.paths('first', [source], bindings.uploadFiles), ['first/2_notes.txt']);
});

test('attachment acknowledgements belong to the same File and session and are only kept after a complete receipt', async () => {
  const memo = new ChatAttachmentUploads();
  const first = new File(['one'], 'notes.txt'), reselected = new File(['two'], 'notes.txt');
  const calls = [];
  const upload = async (session, files) => {
    calls.push([session, files]);
    return { files: files.map(file => ({ path: session + '/' + calls.length + '_' + file.name })) };
  };
  await assert.rejects(memo.paths('a', [first], async () => ({ files: [] })), /confirm/);
  assert.deepEqual(await memo.paths('a', [first], upload), ['a/1_notes.txt']);
  assert.deepEqual(await memo.paths('a', [reselected, first], upload), ['a/2_notes.txt', 'a/1_notes.txt']);
  assert.deepEqual(calls[1], ['a', [reselected]]);
  assert.deepEqual(await memo.paths('b', [first], upload), ['b/3_notes.txt']);
  memo.forget(first, 'a');
  assert.deepEqual(await memo.paths('b', [first], upload), ['b/3_notes.txt']);
  memo.forget(first, 'b');
  assert.deepEqual(await memo.paths('b', [first], upload), ['b/4_notes.txt']);
  assert.deepEqual(await memo.paths('a', [], upload), []);
  assert.equal(calls.length, 4);
});

test('Agent restores text, local files and Library entries only to their original draft', () => {
  const drafts = new AgentDrafts();
  const empty = { message: '', files: [], workspaceFiles: [] };
  const draft = { message: 'in A', files: [new File(['txt'], 'a.txt')], workspaceFiles: [{ id: 'w' }] };
  assert.deepEqual(drafts.sync('a', empty), empty);
  drafts.sync('a', draft);
  assert.deepEqual(drafts.sync('b', draft), empty);
  drafts.sync('b', { ...empty, message: 'in B' });
  assert.deepEqual(drafts.sync('a', empty), draft);
  drafts.sync('a', empty);
  assert.equal(drafts.sync('b', empty).message, 'in B');
  drafts.forget('b');
  assert.deepEqual(drafts.sync('a', empty), empty);
  assert.deepEqual(drafts.sync('b', empty), empty);
  drafts.sync('b', draft);
  assert.deepEqual(drafts.sync('', draft), empty);
  drafts.adopt('created');
  assert.equal(drafts.sync('created', draft), undefined);
  assert.deepEqual(drafts.sync('other', draft), empty);
  assert.deepEqual(drafts.sync('created', empty), draft);
});

test('late file validation cannot add attachments or an error to the next conversation', async () => {
  for (const fail of [false, true]) {
    const f = pageFixture(), wait = deferred();
    const attach = pageHandler('addComposerFiles', { ...f.bindings,
      running: false, goalRunning: false, isWaitingForInteraction: false, addingFilesRef: { current: false },
      setAddingFiles: () => {}, validateUploads: () => wait.promise,
      setFiles: () => f.updates.push('file'), setFilePicker: () => f.updates.push('picker'),
    });
    const pending = attach([new File(['txt'], 'a.txt')]);
    f.navigate();
    if (fail) wait.reject(new Error('invalid'));
    else wait.resolve();
    await pending;
    assert.deepEqual(f.updates, []);
  }
});

test('a rejected replay returns to timed recovery without recursively reopening the same run', async () => {
  const f = pageFixture();
  f.abortRef.current = null;
  const runningRef = { current: false };
  const replay = pageHandler('reconnectRun', { ...f.bindings, runningRef,
    stopStream: () => {}, getChatSessionAuthHeaders: () => ({}),
    streamSSEFromGet: async () => { throw new Error('temporarily unavailable'); },
    fetchSessions: async () => { throw new Error('offline'); },
  });
  await replay({ session_id: 'first', active_run: { id: 'run-1' } }, () => true);
  assert.deepEqual(f.refreshes, []);
  assert.equal(f.abortRef.current, null);
  assert.equal(runningRef.current, false);
  assert.ok(f.updates.some(([event, detail]) => event === 'error' && detail === 'temporarily unavailable'));
});

test('a completed replay cannot immediately rejoin itself through a stale snapshot', async () => {
  const f = pageFixture();
  f.abortRef.current = null;
  const replay = pageHandler('reconnectRun', { ...f.bindings, runningRef: { current: false },
    stopStream: () => {}, getChatSessionAuthHeaders: () => ({}),
    streamSSEFromGet: async () => {}, fetchSessions: async () => [],
  });
  await replay({ session_id: 'first', active_run: { id: 'run-1' } }, () => true);
  assert.deepEqual(f.refreshes, [['first', { syncComposer: false, finishedRun: 'run-1' }]]);
});


test('a retry retires the old view even after the new stream closes', async () => {
  const f = pageFixture();
  f.abortRef.current = null;
  const previous = f.bindings.currentSessionView();
  const start = pageHandler('submitSessionAction', {
    ...f.bindings, runChatStreamAction, runningRef: { current: false },
    getChatSessionAuthHeaders: () => ({}), streamSSEFromPost: async () => {},
    setStartingTurn: () => {}, stopStream: () => {}, fetchSessions: async () => [],
  });
  assert.equal(await start('/retry', {}, 'message failed'), true);
  assert.equal(f.abortRef.current, null);
  assert.equal(previous(), false, 'the pending GET cannot restore the old answer');
  assert.equal(f.bindings.currentSessionView()(), true);
});
