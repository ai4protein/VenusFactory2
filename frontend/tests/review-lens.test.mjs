// Render real JSX with synthetic in-memory snapshots, never a browser profile.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import * as React from "react";
import * as runtime from "react/jsx-runtime";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript-compiler-api";
import * as journal from "../src/lib/reviewJournal.ts";
import * as learning from "../src/lib/reviewLearning.ts";

const source = new URL("../src/components/ReviewLens.tsx", import.meta.url);
const { outputText } = ts.transpileModule(readFileSync(source, "utf8"), {
  fileName: source.pathname,
  compilerOptions: { jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
});

function render(mode, value, overrides = {}) {
  const buttons = [];
  const opened = [];
  const writes = [];
  const capture = factory => (type, props, key) => {
    if (type === "button") buttons.push(props);
    return factory(type, props, key);
  };
  const imports = {
    "react/jsx-runtime": { ...runtime, jsx: capture(runtime.jsx), jsxs: capture(runtime.jsxs) },
    // A server render ordinarily gets a null snapshot. Supply the isolated client state.
    react: { ...React, useSyncExternalStore: (_, read) => read() },
    "../lib/reviewLearning": learning,
    "../lib/reviewJournal": {
      ...journal, persistent: () => false,
      snapshot: name => { assert.equal(name, mode); return value; },
      update: async (...args) => { writes.push(args); return "saved"; },
    },
    "./ReviewLens.css": {},
  };
  const component = {};
  Function("require", "exports", outputText)(name => {
    assert.ok(Object.hasOwn(imports, name), "Unexpected dependency " + name);
    return imports[name];
  }, component);
  const props = {
    mode, phase: "complete", repeat: true, views: ["overview", "activity"],
    recordKey: "PRIVATE/turn", zh: false, onOpen: view => opened.push(view), ...overrides,
  };
  const html = renderToStaticMarkup(React.createElement(component.ReviewLens, props));
  assert.deepEqual(opened, []);
  assert.deepEqual(writes, []);
  assert.doesNotMatch(html, /PRIVATE/);
  return { html, buttons, opened, writes };
}

function record(mode, count, enabled = true, choice = "activity") {
  const views = choice === "files" ? ["overview", "activity", "files"] : ["overview", "activity"];
  const events = Array.from({ length: count }, (_, i) => ({
    id: (i + 1).toString(16).padStart(64, "0"), phase: "complete", repeat: true, views, choice,
  }));
  return JSON.stringify({ protocol: learning.PROTOCOL, mode, enabled, salt: "e".repeat(64), events });
}

test("missing targets, disabled preferences and unreadable history never expose a shortcut", () => {
  assert.equal(render("agent", null, { recordKey: "" }).html, "");
  assert.equal(render("agent", null, { views: ["overview"] }).html, "");
  const initial = render("agent", null);
  assert.match(initial.html, /Enable learning/);
  assert.doesNotMatch(initial.html, /Suggested view|Export history|Pause learning/);
  const paused = render("researcher", record("researcher", 12, false), { zh: true });
  assert.match(paused.html, /启用学习/);
  assert.match(paused.html, /导出历史/);
  assert.doesNotMatch(paused.html, /推荐查看|暂停学习/);
  const broken = render("scientist", "{");
  assert.match(broken.html, /role="alert"/);
  assert.match(broken.html, /Clear preferences/);
  assert.doesNotMatch(broken.html, /Suggested view|Export history|Enable learning/);
});

test("Scientist shows progress before acceptance and limits a shortcut to available views", () => {
  const files = { views: ["overview", "activity", "files"] };
  const frozen = render("scientist", record("scientist", 9, true, "files"), files);
  assert.match(frozen.html, /9\/12/);
  assert.match(frozen.html, /Checking on new records/);
  assert.doesNotMatch(frozen.html, /Suggested view/);
  const accepted = record("scientist", 12, true, "files");
  const visible = render("scientist", accepted, files);
  assert.match(visible.html, /Suggested view · Project files/);
  assert.match(visible.html, /0\/3 → 3\/3/);
  assert.match(visible.html, /Restore/);
  assert.doesNotMatch(render("scientist", accepted).html, /Project files/);
});

test("using an accepted suggestion opens a view without submitting another vote", async () => {
  for (const [mode, title] of [["agent", "Process"], ["researcher", "Sources"]]) {
    const raw = record(mode, 12);
    const { html, buttons, opened, writes } = render(mode, raw);
    assert.ok(html.includes("Suggested view · " + title));
    buttons.find(button => button.className === "vf-review-jump").onClick();
    assert.deepEqual(opened, ["activity"]);
    assert.deepEqual(writes, []);
    await buttons.find(button => button.children === title).onClick();
    assert.deepEqual(opened, ["activity"]);
    assert.deepEqual(writes, [[mode, raw, {
      type: "vote", recordKey: "PRIVATE/turn", choice: "activity",
      context: { phase: "complete", repeat: true, views: ["overview", "activity"] },
    }]]);
  }
});
