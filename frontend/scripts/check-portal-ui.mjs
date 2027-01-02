/**
 * From frontend/ after npm run build, run "node scripts/check-portal-ui.mjs chrome"
 * or use msedge. As in check-profile-ui.mjs the verification environment supplies
 * playwright-core. Every request is intercepted. No backend or real session is used.
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { existsSync, readFileSync, realpathSync, statSync } from "node:fs";
import { resolve, sep } from "node:path";

const { chromium } = createRequire(import.meta.url)("playwright-core");
const channel = process.argv[2] ?? "chrome";
assert.ok(["chrome", "msedge"].includes(channel));
const dist = realpathSync("dist");
const origin = "http://127.0.0.1:49862";
const example = {
  id: "example", name: "Example index", description: "Interface test", category: "search", source: "platform",
  visibility: "public", input_kind: "text", adapter: "personal", available: true, predictable: false, node_kind: "tool",
};

function fixtures(mode) {
  const model = { id: "preview", model: "preview", label: "Preview", provider: "preview", ready: true, supports_tool_use: true };
  const selection = { harness: "codex", model_id: model.id };
  const execution = {
    default: selection, models: [model], combinations: [{ ...selection, ready: true, reasons: [] }],
    harnesses: [{ id: "codex", label: "Codex", modes: ["scientist"], status: "ready", protocols: ["openai"] }],
  };
  return new Map(Object.entries({
    "/api/runtime-config": { mode, workspace_enabled: mode === "local" },
    "/api/quota": { mode, enforced: false, used: 0, remaining: null, limit: null },
    "/api/models": { models: [model], default_model: model.id, expert_model: model.id },
    "/api/chat/sessions": { sessions: [] },
    "/api/chat/agent-execution-options": execution,
    "/api/report/options": { models: [model], default_model: model.id, chapters: [], analyses: [], online: mode === "online" },
    "/api/report/jobs": { items: [], total: 0 },
    "/api/chat/science-goals/catalog": { goals: [], cases: [], families: [], catalog: [], execution },
    "/api/model-platform/catalog": { total: 1, categories: { search: 1 }, items: [example], unavailable_sources: [] },
    "/api/rsi-plaza/cases": { items: [], total: 0, next_offset: null },
  }));
}

async function intercept(page, mode, errors) {
  const api = fixtures(mode);
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", async route => {
    const request = route.request();
    const { origin: requestOrigin, pathname } = new URL(request.url());
    if (requestOrigin !== origin || request.method() !== "GET") {
      errors.push(request.method() + " " + pathname);
      return route.abort();
    }
    if (api.has(pathname)) return route.fulfill({ json: api.get(pathname) });
    const file = resolve(dist, request.isNavigationRequest() ? "index.html" : "." + pathname);
    if (!file.startsWith(dist + sep) || !existsSync(file) || realpathSync(file) !== file || !statSync(file).isFile()) {
      errors.push("Unexpected path " + pathname);
      return route.fulfill({ status: 404, body: "" });
    }
    return route.fulfill({ path: file });
  });
}

async function assertNavigation(page) {
  const nav = page.locator(".workspace-nav");
  await nav.waitFor();
  const language = nav.locator("button[aria-pressed=false]");
  await language.click({ trial: true });
  assert.ok(await nav.evaluate(bar => bar.getBoundingClientRect().top === 0 && window.scrollY === 0));
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
}

async function assertChat(page, lang, mode, slug) {
  const chat = page.locator(".chat-page");
  await chat.waitFor();
  assert.equal(await page.locator(".workspace-nav").count(), 0);
  assert.equal(await page.locator(".vf2-lang").count(), 0);
  assert.ok(await page.locator(".vf2-main").evaluate(el =>
    Math.abs(el.getBoundingClientRect().top) <= 1 && el.clientHeight >= innerHeight - 2));
  assert.equal(await chat.locator(".composer-picker-help, .has-help").count(), 0);
  const scientist = page.getByRole("radio", { name: "Scientist", exact: true });
  await scientist.waitFor();
  assert.equal(await scientist.isDisabled(), mode === "online");
  if (mode === "online") {
    const tip = page.getByRole("tooltip");
    await scientist.hover();
    await tip.waitFor({ state: "visible" });
    assert.equal(await tip.innerText(), lang === "zh" ? "仅限本地" : "Local only");
    assert.equal(await tip.getAttribute("id"), await scientist.getAttribute("aria-describedby"));
    assert.ok(await tip.evaluate(el => {
      const title = el.closest(".new-chat-start").querySelector("h1");
      return el.getBoundingClientRect().top >= title.getBoundingClientRect().bottom;
    }));
    await page.keyboard.press("Escape");
    await tip.waitFor({ state: "hidden" });
    await page.mouse.move(0, 0);
  } else assert.equal(await chat.locator(".new-chat-local-tip").count(), 0);
  const settings = page.locator(".app-sidebar-footer > button");
  await settings.click({ trial: true });
  if (slug !== "agent") return;
  const entry = new URL(page.url());
  const field = chat.locator(".composer textarea:visible").first();
  await field.fill("Example draft");
  await settings.click();
  const langButtons = page.locator("#sidebar-settings-menu .vf2-lang-btn");
  assert.equal(await langButtons.count(), 2);
  for (const next of [lang === "zh" ? "en" : "zh", lang]) {
    await page.locator("#sidebar-settings-menu .vf2-lang-btn[aria-pressed=false]").click();
    await page.waitForURL(url => url.pathname === "/" + next + "/agent/chat" && url.search === entry.search);
    await page.waitForFunction(next =>
      document.documentElement.lang.startsWith(next) &&
      document.querySelector("#sidebar-settings-menu .vf2-lang-btn.active")?.innerText === (next === "en" ? "EN" : "中"), next);
    assert.equal(await field.inputValue(), "Example draft");
    assert.equal(await page.locator(".workspace-nav").count(), 0);
  }
  await page.keyboard.press("Escape");
  await page.locator("#sidebar-settings-menu").waitFor({ state: "detached" });
  assert.ok(await settings.evaluate(el => el === document.activeElement));
  await field.fill("");
}

async function assertDirectoryFocus(page) {
  const section = page.locator(".lp-sources");
  const links = section.locator(".lp-source-list a");
  const filters = section.locator(".lp-source-filters :is(button,select):visible");
  const steps = await links.count() + await filters.count() + 2; // Search and guide.
  await links.last().focus();
  for (let i = 0; i < steps; i++) {
    if (i) await page.keyboard.press("Shift+Tab");
    const info = await section.evaluate(async root => {
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      const target = document.activeElement;
      const box = target.getBoundingClientRect();
      const header = document.querySelector(".landing-masthead").getBoundingClientRect();
      const hit = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
      return {
        inside: root.contains(target), name: target.tagName, hit: target.contains(hit),
        clear: box.top >= header.bottom - 1 && box.bottom <= innerHeight + 1,
        top: box.top, edge: header.bottom,
      };
    });
    assert.ok(info.inside && info.hit && info.clear, "Directory focus " + i + " " + JSON.stringify(info));
  }
  assert.ok(await section.locator(".source-guide").evaluate(el => el === document.activeElement));
}

async function assertSupportedModels(page, home) {
  const hosted = JSON.parse(readFileSync(resolve("src/lib/hostedCatalog.json"), "utf8"));
  const rows = Object.values(hosted.models).flat();
  const section = page.locator("#supported-models");
  const cards = section.locator("#lp-model-list a");
  const field = section.getByRole("searchbox");
  const select = section.locator(".lp-model-filters select");
  let calls = 0;
  await page.route("**/api/model-platform/catalog?*", async route => {
    const query = new URL(route.request().url()).searchParams;
    assert.equal(route.request().method(), "GET");
    assert.equal(query.get("source"), "platform");
    assert.equal(query.get("mine"), "false");
    const first = { ...example, id: "p", name: "Sample index", node_kind: "model", model_type: "pretrained", predictable: true };
    const items = [first, example];
    // The first response cannot replace a complete snapshot.
    if (++calls === 1) first.visibility = "private";
    await route.fulfill({ json: { items, total: items.length, categories: {}, unavailable_sources: [] } });
  });
  await page.goto(home);
  await page.locator(".landing-masthead").waitFor();
  if (await page.locator(".landing-menu").isVisible()) await page.locator(".landing-menu").click();
  await page.locator('#landing-links a[href$="#supported-models"]').click();
  await page.waitForFunction(() => document.activeElement?.id === "supported-models");
  assert.equal(new URL(page.url()).hash, "#supported-models");
  assert.equal(await page.locator("#resource-panel").isHidden(), true);
  assert.ok(await section.evaluate(el => {
    const header = document.querySelector(".landing-masthead").getBoundingClientRect();
    const title = el.querySelector("h2").getBoundingClientRect();
    const next = document.querySelector("#lp-source-title").getBoundingClientRect();
    return title.top >= header.bottom - 1 && next.top > title.top && Math.abs(title.left - next.left) <= 1;
  }));
  const count = () => cards.evaluateAll(links => links.reduce((sum, x) => sum + Number(x.dataset.count), 0));
  assert.equal(await count(), rows.length);
  assert.equal(await cards.count(), await section.locator("li[data-task]").count());
  assert.ok(await cards.evaluateAll(links => links.every(a => {
    const params = new URL(a.href).searchParams;
    return params.get("source") === "platform" && params.get("kind") === "model" &&
      params.get("task") === a.parentElement.dataset.task && !params.has("model") &&
      a.querySelector("span")?.textContent.trim().length > 5;
  })));
  const resources = await page.locator('[data-metric="data"] strong').innerText();
  const choose = async id => {
    if (await select.isVisible()) await select.selectOption(id);
    else {
      const idx = await select.evaluate((el, id) => [...el.options].findIndex(option => option.value === id), id);
      await section.locator(".lp-model-filters button").nth(idx).click();
    }
    assert.equal(await select.inputValue(), id);
  };
  await choose("enabled");
  assert.equal(await count(), hosted.counts.enabled);
  assert.ok(await cards.evaluateAll(links => links.every(a => new URL(a.href).searchParams.get("kind") === "inference")));
  await field.fill("No model with this name 314159");
  await section.locator(".supported-empty button").click();
  assert.equal(await field.inputValue(), "");
  assert.equal(await select.inputValue(), "all");
  assert.ok(await field.evaluate(el => el === document.activeElement));
  await choose("foundation");
  const pager = section.locator(".supported-pages button");
  if (hosted.counts.foundation > 8) {
    const first = await cards.first().getAttribute("href");
    await pager.last().click();
    await page.waitForFunction(() => document.activeElement?.id === "lp-model-list");
    assert.notEqual(await cards.first().getAttribute("href"), first);
    await pager.first().click();
    assert.equal(await cards.first().getAttribute("href"), first);
  }
  await choose("all");
  await field.fill(rows.at(-1).name.toLowerCase());
  assert.ok((await cards.count()) > 0);
  assert.equal(await page.locator(".source-search input").inputValue(), "");
  await field.fill("");
  assert.equal(calls, 0);
  await section.locator(".supported-origin button").click();
  await section.locator(".supported-warning").waitFor();
  assert.equal(await count(), rows.length);
  assert.ok(!(await section.innerText()).includes("Sample index"));
  await section.locator(".supported-origin button").click();
  await section.locator('li[data-task="other"]').waitFor();
  await field.fill("Sample index");
  await section.getByText("Sample index", { exact: true }).waitFor();
  assert.equal(calls, 2);
  assert.equal(await cards.count(), 1);
  assert.equal(await section.locator(".supported-warning").count(), 0);
  assert.equal(await page.locator('[data-metric="variants"] strong').innerText(), "1");
  assert.equal(await page.locator('[data-metric="data"] strong').innerText(), resources);
  // Selecting a task opens the same filtered list in the workspace, without running a model.
  await field.fill("");
  await section.locator('li[data-task="other"] a').click();
  await page.locator(".mp-grid .px-name strong").first().waitFor();
  assert.equal(await page.locator(".mp-mobile-category").inputValue(), "other");
  assert.deepEqual(await page.locator(".mp-grid .px-name strong").allTextContents(), ["Sample index"]);
  assert.ok(await page.locator(".px-task-purpose").isVisible());
  assert.equal(await page.getByRole("dialog").count(), 0);
  await page.goBack();
  await section.locator('li[data-task="other"] a').waitFor();
}

async function checkViewerImport(browser) {
  const manifest = JSON.parse(readFileSync(resolve(dist, ".vite/manifest.json"), "utf8"));
  const entries = Object.entries(manifest).filter(([key]) =>
    key.endsWith("molstar/lib/mol-plugin-ui/index.js"));
  assert.equal(entries.length, 1, "Expected a separate Mol* UI entry");
  const file = entries[0][1].file;
  const page = await browser.newPage({ serviceWorkers: "block" });
  const errors = [], requests = [];
  try {
    await intercept(page, "online", errors);
    page.on("request", request => requests.push(new URL(request.url()).pathname));
    await page.goto(origin);
    await page.locator(".landing").waitFor();
    assert.ok(!requests.includes("/" + file), "The homepage should defer the structure viewer");
    // Import the built module to catch initialization failures across chunks.
    // The browser only needs the bundle, no structures or remote data.
    const exports = await page.evaluate(async path => Object.keys(await import(path)), "/" + file);
    assert.ok(exports.length > 0);
    assert.ok(requests.includes("/" + file));
    assert.deepEqual(errors, []);
    console.log("PASS", channel, "on-demand structure viewer import");
  } finally {
    await page.close();
  }
}

async function check(browser, width, lang, mode) {
  const page = await browser.newPage({
    viewport: { width, height: width <= 390 ? 672 : 900 }, serviceWorkers: "block",
    locale: "zh-CN", reducedMotion: "reduce",
  });
  page.setDefaultTimeout(10000);
  const errors = [];
  try {
    await intercept(page, mode, errors);
    await page.goto(origin);
    await page.locator('.landing[lang="en"]').waitFor();
    if (lang === "zh") await page.locator('.landing-nav button[title="中文"]').click();
    await page.locator('.landing[lang="' + lang + '"]').waitFor();
    const home = page.url();
    await page.locator(".fold-view canvas").waitFor();
    await page.locator(".fold-view img").waitFor({ state: "detached" });
    const viewer = page.locator(".fold");
    assert.equal(await viewer.getAttribute("data-moving"), "false");
    await viewer.locator(".fold-thumbs button").last().click();
    await viewer.locator('a[href$="/1CRN"]').waitFor();
    assert.ok(await viewer.locator(".fold-mode span").evaluateAll(labels =>
      labels.length === 3 && labels.every(el => el.getBoundingClientRect().height <= parseFloat(getComputedStyle(el).lineHeight) + 1)));
    const modes = { agent: "Agent", scientist: mode === "local" ? "Scientist" : "Agent", researcher: "Researcher" };
    for (const [slug, label] of Object.entries(modes)) {
      const links = page.locator('.landing a[data-mode="' + slug + '"]');
      await links.first().waitFor();
      assert.equal(await links.count(), 2);
      assert.equal(await links.first().getAttribute("href"), await links.last().getAttribute("href"));
      const entry = width > 760 ? "card" : "icon";
      await page.locator('[data-mode="' + slug + '"][data-entry="' + entry + '"]').click();
      await page.getByRole("radio", { name: label, checked: true, exact: true }).waitFor();
      assert.ok(new URL(page.url()).searchParams.get("new"));
      const localNotice = mode === "online" && slug === "scientist";
      assert.equal(await page.locator(".new-chat-local").count(), Number(localNotice));
      if (localNotice) {
        await page.getByRole("radio", { name: "Researcher", exact: true }).click();
        await page.locator(".new-chat-local").waitFor({ state: "detached" });
      }
      await assertChat(page, lang, mode, slug);
      await page.goto(home);
    }

    await page.locator(".lp-find").click();
    const search = page.locator("#catalog-search");
    await search.fill("A & B");
    await search.press("Enter");
    await page.locator(".mp-shell").waitFor();
    assert.equal(new URL(page.url()).searchParams.get("q"), "A & B");
    await assertNavigation(page);
    if (width > 760) {
      const filters = page.locator(".mp-filters > button");
      await filters.first().waitFor();
      assert.ok(await filters.evaluateAll(nodes => nodes.every(el => el.getBoundingClientRect().height <= 68)));
    }
    await page.goBack();
    await search.waitFor();
    assert.equal(await search.inputValue(), "A & B");
    await page.locator('[data-metric="data"]').click();
    await page.locator("#lp-source-list li").first().waitFor();
    assert.equal(new URL(page.url()).hash, "#databases");
    await assertDirectoryFocus(page);
    await page.locator(".landing-actions .landing-button").click();
    await page.locator(".chat-page").waitFor();
    await page.locator(".app-sidebar-primary a[href$='/models']").click();
    await page.locator(".mp-section-nav a[href$='/rsi']").click();
    await page.locator(".rsi-plaza").waitFor();
    await assertNavigation(page);
    await page.locator(".workspace-nav button[aria-pressed=false]").click();
    await page.waitForURL(origin + (lang === "zh" ? "/en" : "/zh") + "/models/rsi");
    await assertNavigation(page);
    await assertSupportedModels(page, home);
    assert.deepEqual(errors, []);
    console.log("PASS", channel, width, lang, mode);
  } finally {
    await page.close();
  }
}

const browser = await chromium.launch({ channel, headless: true });
try {
  await checkViewerImport(browser);
  for (const args of [[320, "en", "online"], [390, "zh", "local"], [768, "en", "online"], [1366, "zh", "local"]]) {
    await check(browser, ...args);
  }
} finally {
  await browser.close();
}
