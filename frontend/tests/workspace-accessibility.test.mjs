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
    ["researcher", "Researcher", "en", false],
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
    assert.equal(html.includes('role="tooltip"'), !scientistAvailable);
    assert.equal(scientist.includes("aria-describedby="), !scientistAvailable);
    if (!scientistAvailable) assert.ok(html.includes(lang === "zh" ? "仅限本地" : "Local only"));
    assert.doesNotMatch(html, /role="img"/);
  }
});

test("the same pixel glyph stays decorative in controls and labelled in history", async () => {
  const { ChatModeIcon, ModeLinkIcon } = await vite.ssrLoadModule("/src/components/ChatModeIcon.tsx");
  const silhouettes = new Set();
  for (const [mode, slug, label] of [
    ["science_agent", "agent", "Agent"],
    ["science_expert", "scientist", "Scientist"],
    ["researcher", "researcher", "Researcher"],
  ]) {
    const glyph = renderToStaticMarkup(createElement(ChatModeIcon, { mode }));
    assert.match(glyph, /role="img"/);
    assert.ok(glyph.includes('aria-label="' + label + '"'));
    assert.match(glyph, /viewBox="0 0 16 16"/);
    const link = renderToStaticMarkup(createElement(ModeLinkIcon, { slug }));
    assert.match(link, /aria-hidden="true"/);
    assert.doesNotMatch(link, /aria-label=|role="img"|<image\b/);
    const path = glyph.match(/<path[^>]* d="([^"]+)"/)?.[1];
    assert.ok(path && link.includes(path));
    silhouettes.add(path);
  }
  assert.equal(silhouettes.size, 3);
  assert.equal(renderToStaticMarkup(createElement(ModeLinkIcon, { slug: "missing" })), "");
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

test("the five visible Scientist stages are readable without their tooltips", async () => {
  const { ScientistWelcome } = await vite.ssrLoadModule("/src/components/ScientistWelcome.tsx");
  for (const [lang, stages] of [
    ["zh", ["立项", "规划", "实施", "验收", "交付"]],
    ["en", ["Define", "Plan", "Run", "Assess", "Deliver"]],
  ]) {
    const html = renderToStaticMarkup(createElement(ScientistWelcome, { lang, disabled: false, onExample() {} }));
    const process = html.split("</ol>")[0];
    assert.deepEqual([...process.matchAll(/<strong>([^<]+)<\/strong>/g)].map(m => m[1]), stages);
  }
});

test("both language versions pair every illustrated shortcut with the corresponding new chat", async () => {
  const { HomePage } = await vite.ssrLoadModule("/src/pages/HomePage.tsx");
  const { LanguageProvider } = await vite.ssrLoadModule("/src/lib/i18n.tsx");
  for (const lang of ["en", "zh"]) {
    for (const scientistAvailable of [true, false]) {
      const html = renderToStaticMarkup(createElement(StaticRouter, { location: "/" + lang + "/" },
        createElement(LanguageProvider, null, createElement(HomePage, { scientistAvailable }))));
      const diagram = html.match(/<figure\b[\s\S]*?<\/figure>/)?.[0];
      assert.ok(diagram);
      assert.match(diagram, /<canvas [^>]*role="img"[^>]*aria-label="[^"]*1GFL[^"]*"[^>]*aria-describedby="fold-help"/);
      assert.match(diagram, /href="https:\/\/www.rcsb.org\/structure\/1GFL"/);
      assert.match(diagram, /<svg class="fold-links" aria-hidden="true"/);
      for (const pdb of ["1GFL", "1MBN", "1UBQ", "4HHB", "1CRN"]) {
        assert.ok(diagram.match(/<button [^>]*aria-pressed="(?:true|false)"[^>]*>/g).some(b => b.includes(pdb)));
      }
      assert.equal((diagram.match(/aria-pressed="true"/g) || []).length, 1);
      assert.ok(diagram.includes(lang === "zh" ? "上一个蛋白质" : "Previous protein"));
      assert.match(html, /<h1 [^>]*>Self-evolving <span>AI agents for protein<\/span><\/h1>/);
      const entries = html.match(/<a [^>]*data-entry="[^"]+"[^>]*>/g);
      assert.equal(entries.length, 6);
      for (const mode of ["agent", "scientist", "researcher"]) {
        const links = entries.filter(a => a.includes('data-mode="' + mode + '"'));
        assert.equal(links.length, 2);
        assert.deepEqual(links.map(a => a.match(/data-entry="([^"]+)"/)[1]), ["icon", "card"]);
        const destinations = links.map(a => a.match(/href="([^"]+)"/)[1]);
        assert.equal(destinations[0], destinations[1]);
        const url = new URL(destinations[0].replaceAll("&amp;", "&"), "https://example.test");
        assert.equal(url.pathname, "/" + lang + "/agent/chat");
        assert.equal(url.searchParams.get("mode"), mode);
        assert.match(url.searchParams.get("new"), /^[a-f0-9-]{36}$/);
        assert.equal(url.searchParams.get("entry"), "home");
      }
      assert.equal(html.includes(lang === "zh" ? "仅本地运行" : "Local only"), !scientistAvailable);
    }
  }
});

test("the workspace header always exposes the catalog and preserves the selected language", async () => {
  const { WorkspaceNav } = await vite.ssrLoadModule("/src/components/WorkspaceNav.tsx");
  const { LanguageProvider } = await vite.ssrLoadModule("/src/lib/i18n.tsx");
  for (const lang of ["en", "zh"]) for (const path of ["/models", "/models/rsi", "/databases", "/manual/index", "/agent/chat"]) {
    const html = renderToStaticMarkup(createElement(StaticRouter, { location: "/" + lang + path },
      createElement(LanguageProvider, null, createElement(WorkspaceNav, { path }))));
    for (const key of ["/models", "/models/rsi", "/databases", "/manual/index", "/agent/chat"]) {
      assert.ok(html.includes('href="/' + lang + key + '"'), key);
    }
    const current = html.match(/<a [^>]*aria-current="(?:location|page)"[^>]*>/g);
    assert.equal(current.length, 1);
    assert.ok(current[0].includes('href="/' + lang + path + '"'));
    const active = html.match(/<button [^>]*aria-pressed="true"[^>]*>([^<]+)<\/button>/)[1];
    assert.equal(active, lang === "en" ? "EN" : "中");
  }
});

test("source links select their own section without opening the unrelated tool catalogue", async () => {
  const { HomePage } = await vite.ssrLoadModule("/src/pages/HomePage.tsx");
  const { LanguageProvider } = await vite.ssrLoadModule("/src/lib/i18n.tsx");
  for (const hash of ["", "#modes", "#databases", "#literature", "#tools", "#catalog-search"]) {
    const html = renderToStaticMarkup(createElement(StaticRouter, { location: "/en" + hash },
      createElement(LanguageProvider, null, createElement(HomePage, { scientistAvailable: false }))));
    const open = ["#tools", "#catalog-search"].includes(hash);
    assert.ok(html.indexOf('id="sources"') > html.indexOf('id="modes"'));
    assert.ok(html.indexOf('id="sources"') < html.indexOf('id="cite"'));
    assert.equal(html.includes('aria-expanded="true" aria-controls="resource-panel"'), open);
    assert.equal(html.includes('id="resource-panel" hidden=""'), !open);
    if (hash === "#databases" || hash === "#literature") {
      const filters = html.match(/<div class="lp-source-filters"[\s\S]*?<\/div>/)?.[0];
      assert.ok(filters);
      assert.equal((filters.match(/aria-pressed="true"/g) || []).length, 1);
      assert.ok(filters.match(/<button [^>]*aria-pressed="true"[^>]*>([\s\S]*?)<\/button>/)[1]
        .includes(hash === "#databases" ? "Data" : "Literature"));
    }
  }
});

test("research section marks are distinct, decorative and independent of external images", async () => {
  const { ResearchMark } = await vite.ssrLoadModule("/src/components/ResearchMark.tsx");
  const drawings = new Set();
  for (const kind of ["catalog", "library", "folder", "project", "search", "analytics", "database"]) {
    const html = renderToStaticMarkup(createElement(ResearchMark, { kind, size: 32 }));
    assert.match(html, /aria-hidden="true"/);
    assert.match(html, /focusable="false"/);
    assert.match(html, /viewBox="0 0 16 16"/);
    assert.match(html, /shape-rendering="crispEdges"/);
    assert.doesNotMatch(html, /<image\b|<text\b|aria-label=/);
    drawings.add(html);
  }
  assert.equal(drawings.size, 7);
});

test("the catalog table and cards expose the same status, input and grouped backbones", async () => {
  const { CatalogCard, CatalogTable } = await vite.ssrLoadModule("/src/components/CatalogEntries.tsx");
  const { groupModels } = await vite.ssrLoadModule("/src/lib/plazaGroups.ts");
  const entry = {
    source: "platform", visibility: "public", category: "function", adapter: "function",
    training_dataset: "Journal_Index", model_type: "finetuned", input_format: "CSV",
    description: "Index <test> & notes", id: "a", name: "Index A", backbone: { name: "A" },
  };
  const groups = groupModels([
    { ...entry, available: false },
    { ...entry, id: "b", name: "Index B", available: true, backbone: { name: "B" } },
    { ...entry, id: "c", name: "Draft C", visibility: "private", available: false, disabled_reason: "local_only" },
  ]);
  assert.equal(groups.length, 2);
  assert.equal(groups[0].model.id, "b");
  for (const zh of [false, true]) {
    const open = () => assert.fail("must never start an action during render");
    const table = renderToStaticMarkup(createElement(CatalogTable, { groups, zh, open }));
    assert.equal(table.match(/scope="col"/g)?.length, 4);
    assert.equal(table.match(/scope="row"/g)?.length, 2);
    const grid = groups.map(group => renderToStaticMarkup(createElement(CatalogCard, { group, zh, open }))).join("");
    for (const html of [grid, table]) {
      assert.equal(html.match(/aria-disabled="true"/g)?.length, 1);
      assert.equal(html.match(/aria-disabled="false"/g)?.length, 1);
      assert.ok(html.includes(zh ? "线上无法提供" : "Unavailable online"));
      assert.ok(html.includes(zh ? "使用模型" : "Use model"));
      assert.ok(html.includes(zh ? "仅自己" : "Private"));
      assert.ok(html.includes(zh ? "2 种骨干" : "2 backbones"));
      assert.match(html, /Index &lt;test&gt; &amp; notes/);
      assert.match(html, /Journal_<wbr\/?\s*>Index/);
      assert.match(html, /CSV/);
      assert.doesNotMatch(html, /<test>/);
    }
  }
});

test("portal search, documentation, entries and preprint citation are valid in both languages", async () => {
  const { HomePage } = await vite.ssrLoadModule("/src/pages/HomePage.tsx");
  const { LanguageProvider } = await vite.ssrLoadModule("/src/lib/i18n.tsx");
  const { getManualSection } = await vite.ssrLoadModule("/src/lib/manualCatalog.ts");
  for (const lang of ["zh", "en"]) {
    const html = renderToStaticMarkup(createElement(StaticRouter, { location: "/" + lang + "/" },
      createElement(LanguageProvider, null, createElement(HomePage, { scientistAvailable: false }))));
    const search = html.match(/<form\b[^>]*\srole="search"[^>]*>[\s\S]*?<\/form>/g) ?? [];
    assert.equal(search.length, 1);
    assert.ok(search[0].includes('action="/' + lang + '/models"'));
    const queries = (search[0].match(/<input\b[^>]*>/g) ?? []).filter(tag => /\sname="q"/.test(tag));
    assert.equal(queries.length, 1);
    assert.match(queries[0], /\stype="search"/);
    assert.match(html, /1\.90 Å/);
    assert.ok(html.includes(lang === "zh" ? "平台预印本" : "Platform preprint"));
    const links = Array.from(html.matchAll(/href="\/(?:zh|en)\/manual\/([a-z-]+)"/g), match => match[1]);
    assert.ok(links.length >= 5);
    for (const key of links) assert.ok(key === "index" || getManualSection(key), key);
    const table = html.match(/<table\b[\s\S]*?<\/table>/)?.[0];
    assert.ok(table);
    assert.equal((table.match(/role="columnheader"/g) || []).length, 2);
    const rows = (table.match(/<tr\b[^>]*>[\s\S]*?<\/tr>/g) || []).slice(1);
    assert.equal(rows.length, 5);
    for (const row of rows) {
      assert.match(row, /role="rowheader"/);
      assert.equal((row.match(/role="cell"/g) || []).length, 1);
      assert.ok(row.includes('href="/' + lang + '/models?q='));
      assert.doesNotMatch(row, /href="https:\/\//);
    }
    const bib = decodeURIComponent(html.match(/href="data:text\/plain;charset=utf-8,([^"]+)"/)?.[1]);
    assert.match(bib, /author = \{Yang Tan and Lingrong Zhang .* and Liang Hong\}/);
    assert.match(bib, /eprint = \{2603\.27303\}/);
    assert.match(bib, /archivePrefix = \{arXiv\}/);
    assert.match(bib, /https:\/\/arxiv.org\/abs\/2603\.27303/);
    assert.equal(bib.split("{").length, bib.split("}").length);
  }
});

test("the selectable citation is the last section and is identical to the BibTeX download", async () => {
  const { HomePage } = await vite.ssrLoadModule("/src/pages/HomePage.tsx");
  const { LanguageProvider } = await vite.ssrLoadModule("/src/lib/i18n.tsx");
  const { variantCount } = await vite.ssrLoadModule("/src/lib/platformCoverage.ts");
  const { default: hosted } = await vite.ssrLoadModule("/src/lib/hostedCatalog.json");
  for (const lang of ["en", "zh"]) {
    const html = renderToStaticMarkup(createElement(StaticRouter, { location: "/" + lang },
      createElement(LanguageProvider, null, createElement(HomePage, { scientistAvailable: false }))));
    const code = html.match(/<code id="platform-bibtex"[^>]*>([\s\S]*?)<\/code>/)?.[1];
    const bib = decodeURIComponent(html.match(/href="data:text\/plain;charset=utf-8,([^"]+)"/)?.[1]);
    assert.ok(code);
    assert.equal(code, bib);
    assert.doesNotMatch(html, /id="publications"|landing-publication-rail/);
    assert.ok(html.indexOf('id="modes"') > 0 && html.indexOf('id="modes"') < html.indexOf('id="cite"'));
    assert.match(html, /<\/code><\/pre><\/div><\/section><\/main><footer/);
    assert.ok(html.includes(lang === "zh" ? "复制 BibTeX" : "Copy BibTeX"));
    assert.ok(html.includes(hosted.date));
    for (const [id, value, kind] of [
      ["variants", variantCount(hosted.counts), "model"],
      ["enabled", hosted.counts.enabled, "inference"],
      ["tools", hosted.counts.tools, "tool"],
    ]) {
      const link = html.match(new RegExp('<a [^>]*data-metric="' + id + '"[^>]*>.*?</a>'))?.[0];
      assert.ok(link);
      assert.ok(link.includes("<strong>" + value + "</strong>"));
      assert.ok(link.includes("/" + lang + "/models?source=platform&amp;kind=" + kind + '"'));
    }
  }
});

test("empty or fallback markup does not masquerade as a manual chapter", async () => {
  const { loadManualMarkdown } = await vite.ssrLoadModule("/src/lib/manualContent.ts");
  const original = global.fetch;
  try {
    for (const text of ["", "   \n  ", "  <!DOCTYPE html><body>missing</body>", "<html lang='en'>"]) {
      global.fetch = async () => new Response(text);
      await assert.rejects(loadManualMarkdown("start", "English"));
    }
    for (const type of ["text/html; charset=UTF-8", "application/json"]) {
      global.fetch = async () => new Response("Error", { headers: { "content-type": type } });
      await assert.rejects(loadManualMarkdown("start", "Chinese"));
    }
    global.fetch = async () => new Response("# Manual\n\nExample");
    assert.equal(await loadManualMarkdown("start", "English"), "# Manual\n\nExample");
  } finally {
    global.fetch = original;
  }
});

test("model-backed utilities and registered tools agree across cards and table rows", async () => {
  const { CatalogCard, CatalogTable } = await vite.ssrLoadModule("/src/components/CatalogEntries.tsx");
  const { groupModels } = await vite.ssrLoadModule("/src/lib/plazaGroups.ts");
  const open = () => assert.fail("render must be read only");
  for (const zh of [false, true]) {
    for (const node_kind of ["model", "tool"]) {
      const [group] = groupModels([{
        name: "Index viewer", id: "index", model_type: "tool", node_kind, category: "analysis",
        visibility: "public", available: true, source: "platform", input_format: "CSV",
      }]);
      for (const html of [
        renderToStaticMarkup(createElement(CatalogCard, { group, open, zh })),
        renderToStaticMarkup(createElement(CatalogTable, { groups: [group], open, zh })),
      ]) {
        assert.ok(html.includes(zh ? "使用工具" : "Use tool"));
        assert.ok(!html.includes(zh ? "使用模型" : "Use model"));
      }
    }
  }
});

test("grouped training datasets distinguish variants with the same backbone", async () => {
  const { CatalogCard, CatalogTable } = await vite.ssrLoadModule("/src/components/CatalogEntries.tsx");
  const { groupModels } = await vite.ssrLoadModule("/src/lib/plazaGroups.ts");
  const open = () => assert.fail("render must be read only");
  const groups = groupModels(["one", "two"].map(id => ({
    category: "function", adapter: "function", training_dataset: "Index", name: "Method " + id,
    id, model_type: "finetuned", visibility: "public", available: true, source: "platform",
    input_format: "CSV", backbone: { name: "shared" },
  })));
  assert.equal(groups.length, 1);
  for (const zh of [false, true]) {
    for (const html of [
      renderToStaticMarkup(createElement(CatalogCard, { group: groups[0], open, zh })),
      renderToStaticMarkup(createElement(CatalogTable, { groups, open, zh })),
    ]) {
      assert.ok(html.includes(zh ? "微调数据集" : "Fine-tuning data"));
      assert.ok(html.includes(zh ? "2 个版本" : "2 variants"));
      assert.ok(!html.includes(zh ? "2 种骨干" : "2 backbones"));
    }
  }
});
