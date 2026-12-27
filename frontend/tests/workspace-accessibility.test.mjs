import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";
import { StaticRouter } from "react-router-dom";

// Load the actual TSX components and their CSS without binding a port.
let vite;
before(async () => {
  vite = await createServer({
    server: { middlewareMode: true, hmr: false, watch: null },
    optimizeDeps: { noDiscovery: true, include: [] },
  });
});
after(async () => { await vite?.close(); });

test("mode selection has one keyboard stop and no duplicate accessible icon labels", async () => {
  const { NewChatStart } = await vite.ssrLoadModule("/src/components/NewChatStart.tsx");
  for (const [mode, label, lang, scientistAvailable] of [
    ["science_agent", "Agent", "zh", false],
    ["science_expert", "Scientist", "en", true],
    ["researcher", "Researcher", "zh", true],
  ]) {
    const html = renderToStaticMarkup(createElement(NewChatStart, { mode, lang, scientistAvailable }));
    const controls = html.match(/<button\b[^>]*>/g);
    assert.equal(controls.length, 3);
    const selected = controls.filter(control => control.includes('aria-checked="true"'));
    assert.equal(selected.length, 1);
    assert.ok(selected[0].includes('aria-label="' + label + '"'));
    assert.deepEqual(controls.filter(control => control.includes('tabindex="0"')), selected);
    const scientist = controls.find(control => control.includes('aria-label="Scientist"'));
    assert.equal(scientist.includes("disabled="), !scientistAvailable);
    assert.doesNotMatch(html, /role="img"/);
  }
});

test("only a measured context meter exposes numeric ARIA attributes", async () => {
  const { ContextUsageRing } = await vite.ssrLoadModule("/src/components/ContextUsageRing.tsx");
  const unknown = renderToStaticMarkup(createElement(ContextUsageRing, { lang: "en" }));
  assert.match(unknown, /role="img"/);
  assert.match(unknown, /No usage data yet/);
  assert.doesNotMatch(unknown, /aria-value/);

  const known = renderToStaticMarkup(createElement(ContextUsageRing, {
    lang: "zh", context: { estimated_tokens: 0, budget: 100 },
  }));
  assert.match(known, /role="meter"/);
  assert.match(known, /aria-valuenow="0"/);
  assert.match(known, /aria-valuetext="0%/);
});

test("settings retains the visible deployment label when the sidebar collapses", async () => {
  const { AppSidebar } = await vite.ssrLoadModule("/src/components/AppSidebar.tsx");
  const { LanguageProvider } = await vite.ssrLoadModule("/src/lib/i18n.tsx");
  for (const [lang, mode, label, deployment] of [
    ["en", "local", "Settings", "Local"],
    ["zh", "online", "设置", "在线"],
  ]) {
    function render(collapsed) {
      const sidebar = createElement(AppSidebar, { mode, collapsed });
      return renderToStaticMarkup(createElement(StaticRouter, { location: "/" + lang + "/agent/chat" },
        createElement(LanguageProvider, null, sidebar)));
    }
    assert.ok(render(false).includes("<span>" + label + "</span> <small>" + deployment + "</small>"));
    assert.ok(render(true).includes('aria-label="' + label + ' ' + deployment + '"'));
  }
});

test("Agent suggestions follow the language of the workspace", async () => {
  const { ChatSuggestions } = await vite.ssrLoadModule("/src/components/ChatTimeline.tsx");
  const { LanguageProvider } = await vite.ssrLoadModule("/src/lib/i18n.tsx");
  for (const lang of ["en", "zh"]) {
    const html = renderToStaticMarkup(createElement(StaticRouter, { location: "/" + lang + "/agent/chat" },
      createElement(LanguageProvider, null, createElement(ChatSuggestions, { onPick() {} }))));
    assert.equal(html.match(/class="chat-suggested-btn"/g)?.length, 4);
    assert.equal(html.includes("Analyze my data"), lang === "en");
    assert.equal(html.includes("分析数据"), lang === "zh");
  }
});

test("Scientist localizes goal labels, tooltips and accessible descriptions together", async () => {
  const { ScientistWelcome } = await vite.ssrLoadModule("/src/components/ScientistWelcome.tsx");
  for (const [lang, labels, description] of [
    ["en", ["Improve enzyme activity", "Learn from a small dataset", "Extend a published study", "Develop an enzyme mining model"], "Build a predictor from wet-lab measurements."],
    ["zh", ["提高酶活性", "小样本建模", "延伸研究", "酶挖掘模型"], "根据实验测量数据构建预测模型。"],
  ]) {
    const html = renderToStaticMarkup(createElement(ScientistWelcome, { lang, disabled: false, onExample() {} }));
    const goals = html.split('class="scientist-start-examples"')[1].split("</div>")[0];
    assert.deepEqual([...goals.matchAll(/<strong>([^<]+)<\/strong>/g)].map(match => match[1]), labels);
    assert.ok(goals.includes(`title="${description}"`));
    assert.ok(goals.includes(`aria-description="${description}"`));
  }
});

test("completed example cards follow the workspace language in both modes", async () => {
  const { CompletedExamples } = await vite.ssrLoadModule("/src/components/CompletedExamples.tsx");
  for (const [mode, lang, titles, detail] of [
    ["scientist", "en", ["Peptide composition tool", "PETase data retrieval"], "Public data · validation · project files"],
    ["scientist", "zh", ["肽组成分析工具", "PETase 数据检索"], "公开数据 · 验证 · 项目文件"],
    ["researcher", "en", ["ABL1 · Mouse", "Hemoglobin α · Human"], "8 topics · evidence and model predictions"],
    ["researcher", "zh", ["ABL1 · 小鼠", "血红蛋白 α 链 · 人"], "8 个主题 · 证据与模型预测"],
  ]) {
    const html = renderToStaticMarkup(createElement(CompletedExamples, { mode, lang }));
    assert.deepEqual([...html.matchAll(/<strong>([^<]+)<\/strong>/g)].map(match => match[1]), titles);
    assert.ok(html.includes(`<small>${detail}</small>`));
  }
});
