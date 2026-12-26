import { test } from "node:test";
import assert from "node:assert/strict";
import {
  fetchBundle, fetchDiagnostic, loadNotebook, notebookOptions, parentRuns, stepRequest, submitStep,
} from "../src/lib/researchNotebook.ts";

const agent = {
  id: "a".repeat(32), topic: "review_indexing", step: "agent", status: "complete",
  summary: "Evidence summary", route: "desktop", model: "test", total_tokens: null,
  created_at: "2026-01-01T00:00:00Z",
};
const scientist = { ...agent, id: "b".repeat(32), step: "scientist", parent_id: agent.id,
  total_tokens: 27, decision: "retain", created_at: "2026-01-02T00:00:00Z" };
const report = { ...scientist, id: "c".repeat(32), step: "researcher", parent_id: scientist.id };
const failed = { ...scientist, id: "d".repeat(32), status: "failed", error: "No data" };
const other = { ...agent, id: "e".repeat(32), topic: "open_access" };
const book = { enabled: true, route: "desktop", model: "test",
  steps: ["agent", "scientist", "researcher"], runs: [agent, scientist, failed, report, other] };

test("disabled, unsupported, malformed or misrouted notebooks cannot enable local steps", () => {
  for (const value of [
    null, {}, { ...book, enabled: false }, { ...book, steps: ["remote"] },
    { ...book, route: "unknown" }, { ...book, runs: [{}] },
    { ...book, runs: [{ ...agent, id: ".." }] }, { ...book, runs: [{ ...agent, total_tokens: -1 }] },
  ]) assert.equal(notebookOptions(value, true), null);
  assert.equal(notebookOptions(book, false), null);
  assert.equal(notebookOptions({ ...book, route: "free" }, false), null);
  const free = notebookOptions({ ...book, route: "free", steps: [...book.steps, "execute"],
    runs: [{ ...agent, route: "free" }] }, false);
  assert.deepEqual(free.steps, ["agent", "researcher"]);
  assert.equal(stepRequest(free, agent.topic, "scientist", agent.id), null);
  assert.deepEqual(stepRequest(free, agent.topic, "researcher", agent.id),
    { step: "researcher", topic: agent.topic, parent_id: agent.id });
});

test("the final generation can be reported, with earlier branches still available for revision", () => {
  const final = { ...scientist, id: "f".repeat(32), generation: 3 };
  const data = { ...book, runs: [final, ...book.runs] };
  assert.equal(stepRequest(data, final.topic, "scientist", final.id), null);
  assert.equal(stepRequest(data, final.topic, "researcher", final.id).parent_id, final.id);
  assert.equal(stepRequest(data, final.topic, "scientist", scientist.id).parent_id, scientist.id);
  for (const record of [{ generation: -1 }, { generation: 0.5 }, { parent_id: "../" }, { created_at: "unknown" }]) {
    assert.equal(notebookOptions({ ...book, runs: [{ ...final, ...record }] }, true), null);
  }
});

test("delayed feedback stays on private records and never becomes a browser-supplied policy", async () => {
  const row = { ...scientist, governor: "learning-v1", generation: 3, decision: "rollback",
    decision_reason: "credit_audit", feedback_year: 2021, feedback_label: "false_accept" };
  const configured = { ...book, new_governor: "learning-v1", runs: [row] };
  const current = notebookOptions(configured, true);
  assert.equal(current.new_governor, "learning-v1");
  assert.deepEqual(current.runs, [row]);
  assert.equal(notebookOptions({ ...configured, route: "free", runs: [] }, false).new_governor, undefined);
  assert.equal(notebookOptions({ ...configured, route: "free", runs: [{ ...agent, route: "free",
    governor: "learning-v1" }] }, false), null);
  assert.deepEqual(stepRequest(current, row.topic, "researcher", row.id),
    { topic: row.topic, step: "researcher", parent_id: row.id });
  assert.equal(await fetchDiagnostic("sid", row, new AbortController().signal), null);
  for (const patch of [{ feedback_year: 2025 }, { feedback_label: "other" }, { generation: 2 },
    { decision: "accept" }, { decision_reason: "audit_uncertain" }, { governor: "adaptive-v1" }]) {
    assert.equal(notebookOptions({ ...configured, runs: [{ ...row, ...patch }] }, true), null);
  }
  const before = { ...scientist, governor: "learning-v1", generation: 1, decision: "reject",
    decision_reason: "credit_gate" };
  assert.deepEqual(notebookOptions({ ...configured, runs: [before] }, true).runs, [before]);
});

test("a historical review is opt-in on desktop and never resubmits a model request", async t => {
  assert.equal(notebookOptions(book, true).diagnostics, false);
  assert.equal(notebookOptions({ ...book, diagnostics: true }, true).diagnostics, true);
  assert.equal(notebookOptions({ ...book, route: "free", diagnostics: true, runs: [] }, false).diagnostics, false);
  const calls = [];
  const run = { ...scientist, decision: "accept", generation: 2 };
  const review = { run_id: run.id, recorded: "accept", action: "rollback", reason: "audit_uncertain",
    gate_year: 2021, audit_year: 2022, gate_z: 0, audit_z: 2/3, positive_gates: 1, misses: 0 };
  const queue = [review, { ...review, recorded: "reject" }, { ...review, run_id: agent.id },
    { ...review, reason: "replicated" }, { ...review, reason: "unexpected" }, { ...review, misses: 2 }];
  mockGlobals(t, {
    localStorage: { getItem: k => k === "vf2_chat_session_token_map" ? JSON.stringify({ sid: { token: "qa" } }) : null },
    fetch: async (url, req) => { calls.push([url, req]); return Response.json(queue.shift()); },
  });
  const { signal } = new AbortController();
  for (const r of [agent, failed, report, { ...run, route: "free" }, { ...run, governor: "adaptive-v1" }]) {
    assert.equal(await fetchDiagnostic("sid", r, signal), null);
  }
  assert.equal(calls.length, 0);
  assert.deepEqual(await fetchDiagnostic("sid", run, signal), review);
  while (queue.length) assert.equal(await fetchDiagnostic("sid", run, signal), null);
  for (const [url, req] of calls) {
    assert.equal(url, "/api/chat/sessions/sid/evidence/" + run.id + "/diagnostic");
    assert.equal(req.headers["x-session-access-token"], "qa");
    assert.equal(req.mode, "same-origin");
    assert.equal(req.cache, "no-store");
    assert.equal(req.body, undefined);
    assert.equal(req.method ?? "GET", "GET");
  }
});

test("only successful same-topic evidence or tests can be used for a new test or report", () => {
  const topic = agent.topic;
  assert.deepEqual(parentRuns(book.runs, topic), [scientist, agent]);
  assert.deepEqual(stepRequest(book, topic, "agent", scientist.id), { step: "agent", topic });
  assert.deepEqual(stepRequest(book, topic, "scientist", ""), { step: "scientist", topic });
  assert.equal(stepRequest(book, topic, "researcher", ""), null);
  assert.equal(stepRequest(book, "unlisted", "agent", ""), null);
  for (const step of ["scientist", "researcher"]) {
    for (const id of [other.id, report.id, failed.id, "absent"]) {
      assert.equal(stepRequest(book, topic, step, id), null);
    }
    for (const id of [agent.id, scientist.id]) {
      assert.deepEqual(stepRequest(book, topic, step, id), { step, topic, parent_id: id });
    }
  }
  const running = { ...book, runs: [{ ...agent, status: "running" }] };
  assert.equal(stepRequest(running, topic, "agent", ""), null);
});

function mockGlobals(t, replacements) {
  for (const [name, value] of Object.entries(replacements)) {
    const prior = Object.getOwnPropertyDescriptor(globalThis, name);
    Object.defineProperty(globalThis, name, { configurable: true, value });
    t.after(() => prior ? Object.defineProperty(globalThis, name, prior) : delete globalThis[name]);
  }
}

test("read, submit and ZIP carry the active session credentials and never send the transcript", async t => {
  const calls = [], events = [];
  const track = new AbortController();
  const sid = "owner";
  const stored = {
    vf2_chat_session_token_map: { owner: { token: "session-owner" }, other: { token: "unrelated" } },
    vf_online_quota_v1: { email: "test@example.org", key: "test-only" },
  };
  mockGlobals(t, {
    localStorage: { getItem: key => JSON.stringify(stored[key]) },
    window: { dispatchEvent: event => events.push(event.type) },
    fetch: async (url, init) => {
      calls.push([url, init]);
      if (url.endsWith("/bundle")) return new Response("PK", { headers: { "Content-Type": "application/zip" } });
      return Response.json(init.method === "POST" ? report : book);
    },
  });
  const state = await loadNotebook(sid, true, track.signal);
  const body = stepRequest(state, agent.topic, "researcher", scientist.id);
  assert.deepEqual(await submitStep(sid, body, track.signal), report);
  assert.equal((await fetchBundle(sid, report.id, track.signal)).type, "application/zip");
  assert.deepEqual(events, ["vf:quota-changed"]);
  assert.equal(calls.length, 3);
  const base = "/api/chat/sessions/owner/evidence";
  assert.deepEqual(calls.map(c => c[0]), [base, base, base + "/" + report.id + "/bundle"]);
  assert.deepEqual(JSON.parse(calls[1][1].body), { topic: agent.topic, step: "researcher", parent_id: scientist.id });
  for (const [, init] of calls) {
    assert.equal(init.headers["x-session-access-token"], "session-owner");
    assert.equal(init.headers["X-Venus-Quota-Key"], "test-only");
    assert.equal(init.mode, "same-origin");
    assert.equal(init.redirect, "error");
    assert.equal(init.cache, "no-store");
    assert.equal(init.signal, track.signal);
  }
});

test("unavailable APIs hide the notebook, and stale bundles and mismatched responses are rejected", async t => {
  const queue = [
    new Response("", { status: 404 }), new Response("unavailable", { status: 503 }),
    new Response("<html>Login</html>", { headers: { "Content-Type": "text/html" } }),
    Response.json(other), Response.json({ ...agent, parent_id: scientist.id }),
    Response.json({ detail: "Please wait" }, { status: 409 }),
  ];
  mockGlobals(t, { fetch: async () => queue.shift(), window: { dispatchEvent() {} } });
  const { signal } = new AbortController();
  assert.equal(await loadNotebook("sid", true, signal), null);
  assert.equal(await loadNotebook("sid", true, signal), null);
  await assert.rejects(fetchBundle("sid", "../file", signal), /Invalid record/);
  assert.equal(await fetchBundle("sid", report.id, signal), null);
  const body = stepRequest(book, agent.topic, "agent", "");
  assert.equal(await submitStep("sid", body, signal), null);
  assert.equal(await submitStep("sid", body, signal), null);
  await assert.rejects(submitStep("sid", body, signal), /Please wait/);
});
