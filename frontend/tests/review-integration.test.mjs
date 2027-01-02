import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import ts from "typescript-compiler-api";
import { buildConversationProcesses, isProcessItem } from "../src/lib/conversationProcess.ts";
import { goalRunStatus } from "../src/lib/scienceGoalFeed.ts";
import { isRunActive } from "../src/lib/runProgress.ts";

// Evaluate the real page guards and JSX callbacks without mounting an app,
// loading private records or supplying any of the execution handlers.
function component(file) {
  const text = readFileSync(new URL("../src/" + file + ".tsx", import.meta.url), "utf8");
  const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const nodes = [];
  function visit(node) { nodes.push(node); ts.forEachChild(node, visit); }
  visit(source);
  const evaluate = (expression, props) => {
    const { outputText } = ts.transpileModule("const value = (" + expression + ");", {
      compilerOptions: { target: ts.ScriptTarget.ES2020, jsx: ts.JsxEmit.React, jsxFactory: "capture" },
    });
    return Function(...Object.keys(props), outputText + "\nreturn value;")(...Object.values(props));
  };
  return {
    read(name, props = {}) {
      const fn = nodes.find(n => ts.isFunctionDeclaration(n) && n.name?.text === name);
      const init = nodes.find(n => ts.isVariableDeclaration(n) && n.name.getText(source) === name)?.initializer;
      return evaluate((fn ?? init).getText(source), props);
    },
    enabled(child, props) {
      const node = nodes.find(n => ts.isJsxSelfClosingElement(n) && n.tagName.getText(source) === child);
      const attr = node.attributes.properties.find(a => a.name?.text === "reviewEnabled");
      return evaluate(attr.initializer.expression.getText(source), props);
    },
    lens(props) {
      const node = nodes.find(n => ts.isJsxSelfClosingElement(n) && n.tagName.getText(source) === "ReviewLens");
      return evaluate(node.getText(source), { ReviewLens: "ReviewLens", capture: (_, p) => p, ...props });
    },
  };
}
const page = component("pages/ChatPage");
const timeline = component("components/ChatTimeline");
const workbench = component("components/ResearchWorkbench");
const researcher = component("components/ResearcherPanel");

test("local review stays off until the active mode, record and runtime agree", () => {
  const local = {
    workspaceEnabled: true, isLocalMode: true, researcherMode: false, routeSessionId: "s",
    sessionId: "s", routeMode: "science_agent", chatMode: "science_agent",
  };
  const allowed = overrides => page.read("reviewEnabled", { ...local, ...overrides });
  assert.equal(allowed({}), true);
  for (const overrides of [
    { workspaceEnabled: false }, { isLocalMode: false }, { routeSessionId: "" },
    { sessionId: "old" }, { routeMode: "science_expert" },
  ]) assert.equal(allowed(overrides), false);
  const ready = {
    reviewEnabled: true, sessionId: "s", snapshot: { session_id: "s", status: "completed" },
    pendingTurn: null, startingTurn: false, isWaitingForInteraction: false, agentWorking: false,
  };
  assert.equal(page.enabled("ChatTimeline", ready), true);
  for (const input of [
    { snapshot: { session_id: "old", status: "completed" } }, { snapshot: { session_id: "s", status: "stopped" } },
    { agentWorking: true }, { pendingTurn: {} }, { startingTurn: true }, { isWaitingForInteraction: true },
  ]) assert.equal(page.enabled("ChatTimeline", { ...ready, ...input }), false);
  assert.equal(page.enabled("ResearcherPanel", { reviewEnabled: false, researcherMode: true }), false);
  assert.equal(page.enabled("ScienceGoalPanel", { reviewEnabled: false, routeMode: "science_expert" }), false);
});

test("Agent opens only the current complete answer and its own process", () => {
  const agentReview = timeline.read("agentReview", { isProcessItem });
  const input = [
    { role: "user", content: "PRIVATE" }, { role: "assistant", kind: "status", content: "PRIVATE" },
    { role: "assistant", content: "PRIVATE" }, { role: "user", content: "PRIVATE" },
    { role: "assistant", content: "PRIVATE", turn_id: "turn-b" },
  ];
  const previous = buildConversationProcesses(input, [], false);
  assert.equal(agentReview(input, previous, 4, "session"), null);
  assert.equal(agentReview(input, previous, 2, "session"), null);
  const first = agentReview(input.slice(0, 3), previous, 2, "session");
  assert.equal(first.recordKey, "session/user/0");
  assert.equal(first.repeat, false);
  const calls = [{ name: "read", turn_id: "turn-b" }];
  for (const turn_id of ["unknown-old", undefined]) {
    const orphan = buildConversationProcesses(input, [{ name: "read", turn_id }], false);
    assert.equal(agentReview(input, orphan, 4, "session"), null);
  }
  const groups = buildConversationProcesses(input, calls, false);
  assert.equal(agentReview(input, buildConversationProcesses(input, calls, true), 4, "session"), null);
  assert.equal(agentReview(input, groups, 4, ""), null);
  assert.equal(agentReview([...input, { role: "assistant", kind: "checkpoint", content: "?" }], groups, 5, "session"), null);
  const review = agentReview(input, groups, 4, "session");
  assert.equal(review.process, groups[1]);
  const moves = [];
  const processRef = { current: { open: false, scrollIntoView() { moves.push("process"); } } };
  const replyRef = { current: { scrollIntoView() { moves.push("answer"); } } };
  const lens = timeline.lens({ review, lang: "zh", processRef, replyRef });
  assert.deepEqual(lens.views, ["overview", "activity"]);
  assert.equal(lens.phase, "complete");
  assert.equal(lens.repeat, true);
  assert.equal(lens.recordKey, "session/turn/turn-b");
  assert.ok(!JSON.stringify(lens).includes("PRIVATE"));
  assert.equal(processRef.current.open, false);
  assert.deepEqual(moves, []);
  lens.onOpen("activity");
  assert.equal(processRef.current.open, true);
  lens.onOpen("overview");
  assert.deepEqual(moves, ["process", "answer"]);
});

test("Scientist keeps one key across revisions and enables the file tab only with visible files", () => {
  const goalReview = workbench.read("goalReview", { goalRunStatus, isRunActive });
  const moves = [];
  const lens = (g, files = []) => workbench.lens({
    g: { ...g, id: "g", objective: "PRIVATE" }, sessionId: "s", zh: false, files, goalReview,
    setTab: tab => moves.push(tab), selectStage: stage => moves.push("logs-" + stage),
  });
  const first = lens({ status: "paused", cycles: [{}] });
  assert.equal(first.phase, "waiting");
  assert.equal(first.repeat, false);
  assert.deepEqual(first.views, ["overview", "activity"]);
  first.onOpen("files");
  assert.deepEqual(moves, []);
  const second = lens({ status: "paused", worker_alive: true, queue: { status: "queued" },
    research: { live: { phase: { episode: 2 } } } }, ["PRIVATE"]);
  assert.equal(second.phase, "active");
  assert.equal(second.repeat, true);
  assert.equal(second.recordKey, first.recordKey);
  assert.equal(second.recordKey, "s/g");
  assert.ok(!JSON.stringify(second).includes("PRIVATE"));
  assert.deepEqual(second.views, ["overview", "activity", "files"]);
  assert.deepEqual(moves, []);
  for (const view of second.views) second.onOpen(view);
  assert.deepEqual(moves, ["plan", "logs-all", "project"]);
  assert.equal(lens({ status: "interrupted" }).phase, "interrupted");
  assert.equal(lens({ status: "completed" }).phase, "complete");
  assert.equal(lens({ status: "waiting_for_input" }).phase, "waiting");
});

test("Researcher switches between report and sources only for a matching visible report", () => {
  const reportReview = researcher.read("reportReview", { pending: researcher.read("pending") });
  const job = { id: "r", status: "completed", report: "PRIVATE", sources: [{ text: "PRIVATE" }] };
  assert.equal(reportReview(job, "stale"), null);
  assert.equal(reportReview({ ...job, report: "" }, "r"), null);
  assert.equal(reportReview({ ...job, sources: [] }, "r"), null);
  assert.equal(reportReview({ ...job, chapters: [{ attempts: 2 }] }, "r").repeat, true);
  const opts = { reviewEnabled: true, job, options: { online: false }, routeJobId: "r", reportReview };
  assert.ok(!researcher.read("review", { ...opts, options: undefined }));
  assert.ok(!researcher.read("review", { ...opts, options: { online: true } }));
  const moves = [];
  const review = researcher.read("review", opts);
  const lens = researcher.lens({ job, zh: true, review, setView: view => moves.push(view) });
  assert.equal(lens.phase, "complete");
  assert.equal(lens.recordKey, "r");
  assert.ok(!JSON.stringify(lens).includes("PRIVATE"));
  assert.deepEqual(lens.views, ["overview", "activity"]);
  assert.deepEqual(moves, []);
  for (const view of lens.views) lens.onOpen(view);
  assert.deepEqual(moves, ["report", "sources"]);
});
