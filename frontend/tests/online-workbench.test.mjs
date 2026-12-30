import assert from "node:assert/strict";
import test from "node:test";
import { chatStreamReducer, sanitizeChatSnapshot } from "../src/lib/chatStreamState.ts";
import { matchesSubmittedTurn } from "../src/lib/pendingChatTurn.ts";
import { watchJob } from "../src/lib/jobProgress.ts";
import { agentFailureHint } from "../src/pages/chat/chatMessages.ts";
import { modelPlazaRoute, plmDestinations } from "../src/lib/modelPlazaNavigation.ts";

const turn = { role: "user", turn_id: "a", content: "Short question" };
const draft = { sessionId: "s", text: "This request", previousUsers: [turn], attachments: [] };

test("only a new matching receipt can remove an interrupted submission", () => {
  const accepted = { ...turn, content: draft.text, turn_id: "b" };
  assert.equal(matchesSubmittedTurn([turn], draft), false);
  assert.equal(matchesSubmittedTurn([turn, { ...accepted, role: "assistant" }], draft), false);
  assert.equal(matchesSubmittedTurn([turn, { ...accepted, content: "This request changed" }], draft), false);
  assert.equal(matchesSubmittedTurn([turn, accepted], draft), true);
  assert.equal(matchesSubmittedTurn([accepted], draft), true);
  assert.equal(matchesSubmittedTurn([turn, accepted], { ...draft, previousUsers: [turn, accepted] }), false);
  assert.equal(matchesSubmittedTurn([turn, { ...accepted, content: "This request\nAttached files: stored.txt" }],
    { ...draft, attachments: ["notes.txt"] }), true);
});

test("failure notices use local, public descriptions only", () => {
  assert.match(agentFailureHint("model_response_empty", false), /no answer/);
  assert.match(agentFailureHint("model_response_empty", true), /正文/);
  assert.doesNotMatch(agentFailureHint("private backend detail", false), /private/);
  assert.doesNotMatch(agentFailureHint(undefined, true), /undefined/);
});

test("English and Chinese answers with status words survive a stream boundary", () => {
  const examples = ["Thinking about this combination is useful.", "He is preparing clarification questions for a review.",
    "准备澄清是这段话的原文。", "正在总结这个词在这里作谓语。", "A guide to writing sub-reports."];
  for (const content of examples) for (const status of ["completed", "waiting_for_user", "failed"]) {
    const answer = { role: "assistant", kind: "text", content };
    const snapshot = { session_id: "s", history: [turn, answer], status };
    assert.deepEqual(sanitizeChatSnapshot(snapshot).history, [turn, answer]);
    const state = chatStreamReducer({ snapshot: { ...snapshot, status: "started" }, streamingIdx: 1 }, { type: "state", snapshot });
    assert.deepEqual(state.snapshot.history, [turn, answer]);
  }
  for (const item of [{ kind: "thinking", content: "private" }, { phase: "preparing", content: "busy" },
    { content: "🤔 **Principal Investigator** is preparing clarification questions..." }]) {
    const snapshot = { session_id: "s", history: [turn, { ...item, role: "assistant" }], status: "completed" };
    assert.deepEqual(sanitizeChatSnapshot(snapshot).history, [turn]);
  }
});

test("the same three PLM tasks own all existing direct links", () => {
  assert.deepEqual(plmDestinations.map(x => x[1]), ["Train", "Evaluation", "Custom Prediction"]);
  for (const [path] of plmDestinations) for (const lang of ["en", "zh"]) {
    assert.equal(modelPlazaRoute("/" + lang + "/models/" + path + "/").section, path);
  }
  assert.deepEqual(modelPlazaRoute("/en/models/new"), { section: "training", tabular: true });
});

test("a user can recheck a missing job once without resubmitting or scheduling a second poll", async () => {
  const updates = [];
  let attempts = 0;
  const monitor = watchJob({
    async read() {
      attempts++;
      if (attempts === 1) throw Object.assign(new Error("missing"), { status: 404 });
      return { id: "a", status: "completed" };
    },
    error: (_, permanent) => updates.push(permanent),
    update: job => updates.push(job.status),
  });
  try {
    await new Promise(resolve => setImmediate(resolve));
    assert.deepEqual(updates, [true]);
    await monitor.resume();
    assert.equal(attempts, 2);
    assert.deepEqual(updates, [true, "completed"]);
  } finally { monitor.stop(); }
});
