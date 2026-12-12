import test from "node:test";
import assert from "node:assert/strict";
import { goalRunStatus, scienceGoalFeed } from "../src/lib/scienceGoalFeed.ts";
import { listGoals, controlGoal, createGoal, provideResearchInput, answerResearchInteraction } from "../src/lib/scienceGoals.ts";

function browser(t) {
  const storage = { getItem: () => null };
  for (const [key, value] of Object.entries({
    document: { visibilityState: "visible" }, window: Object.assign(new EventTarget(), { localStorage: storage }),
    localStorage: storage, fetch: globalThis.fetch,
  })) {
    const previous = globalThis[key];
    t.after(() => { if (previous === undefined) delete globalThis[key]; else globalThis[key] = previous; });
    globalThis[key] = value;
  }
}

const goal = status => ({ id: "first", status });
const other = { id: "second", status: "completed" };

test("an earlier poll cannot replace a pause, resume or cancel response or clear a newer read", async t => {
  browser(t);
  const calls = [], latest = [], errors = [];
  const view = scienceGoalFeed(() => new Promise((resolve, reject) => calls.push({ resolve, reject })),
    goals => latest.push(goals), error => errors.push(error), false);
  t.after(view.stop);
  const initial = view.refresh();
  calls[0].resolve({ goals: [goal("active"), other] });
  await initial;
  const stale = view.refresh();
  await view.refresh();
  assert.equal(calls.length, 2, "concurrent focus must not duplicate a read");
  view.commit(goal("paused"));
  const newer = view.refresh();
  calls[1].resolve({ goals: [goal("active")] });
  await stale;
  assert.deepEqual(latest.at(-1), [goal("paused"), other]);
  await view.refresh();
  assert.equal(calls.length, 3, "old completion cannot release the newer request");
  view.commit(goal("active"));
  calls[2].reject(new Error("stale"));
  await newer;
  view.commit(goal("cancelled"));
  assert.deepEqual(latest.map(([first]) => first.status), ["active", "paused", "active", "cancelled"]);
  assert.deepEqual(errors, []);
});

test("navigation discards late responses and never restarts a stopped session", async t => {
  browser(t);
  const calls = [], seen = [];
  const view = scienceGoalFeed(() => new Promise(resolve => calls.push(resolve)), value => seen.push(value), assert.fail, false);
  const pending = view.refresh();
  view.stop();
  calls[0]({ goals: [goal("active")] });
  await pending;
  view.commit(goal("paused"));
  await view.refresh();
  assert.equal(calls.length, 1);
  assert.deepEqual(seen, []);
});

test("a goal created before the initial read is visible immediately and preserves earlier topics", async t => {
  browser(t);
  const calls = [], seen = [];
  const view = scienceGoalFeed(() => new Promise(resolve => calls.push(resolve)), value => seen.push(value), assert.fail, false);
  t.after(view.stop);
  const stale = view.refresh();
  view.commit(goal("preparing"));
  assert.deepEqual(seen, [[goal("preparing")]]);
  calls[1]({ goals: [goal("active"), other] });
  calls[0]({ goals: [] });
  await stale;
  assert.deepEqual(seen.at(-1), [goal("active"), other]);
});

for (const [action, send] of [
  ["create", () => createGoal("one", {}, "request-123")],
  ["pause", () => controlGoal("one", "first", "pause")],
  ["resume", () => controlGoal("one", "first", "resume")],
  ["revision", () => provideResearchInput("one", "first", "edit")],
  ["answer", () => answerResearchInteraction("one", "first", {})],
]) {
  test(action + " supersedes an outstanding GET only for its session", async t => {
    browser(t);
    const reads = [];
    globalThis.fetch = (_, options) => options.method === "POST"
      ? Promise.resolve(Response.json(goal("paused")))
      : new Promise(resolve => reads.push(resolve));
    const old = listGoals("one"), peer = listGoals("two");
    await send();
    const fresh = listGoals("one");
    assert.notEqual(fresh, old);
    assert.equal(listGoals("two"), peer);
    assert.equal(listGoals("one"), fresh);
    await Promise.resolve();
    assert.equal(reads.length, 3);
    reads[0](Response.json({ goals: [] }));
    reads[1](Response.json({ goals: [other] }));
    reads[2](Response.json({ goals: [goal("paused")] }));
    await Promise.all([old, peer, fresh]);
    assert.equal((await fresh).goals[0].status, "paused");
  });
}

test("queued resumes stay visible until their worker advances the checkpoint", () => {
  const queued = { status: "queued", cancel_requested: false };
  for (const status of ["paused", "interrupted", "waiting_for_input", "active"]) {
    const item = { ...goal(status), worker_alive: true, queue: queued };
    assert.equal(goalRunStatus(item), "queued");
    assert.equal(goalRunStatus({ ...item, worker_alive: false }), status);
    assert.equal(goalRunStatus({ ...item, queue: { status: "cancelled" } }), status);
    assert.equal(item.status, status);
  }
  assert.equal(goalRunStatus({ ...goal("paused"), worker_alive: true, queue: { status: "running" } }), "running");
  assert.equal(goalRunStatus({ ...goal("completed"), worker_alive: true, queue: queued }), "completed");
  assert.equal(goalRunStatus(undefined), "");
});
