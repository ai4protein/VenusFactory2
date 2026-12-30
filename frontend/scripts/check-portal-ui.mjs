/**
 * From frontend/ after npm run build, run "node scripts/check-portal-ui.mjs chrome"
 * or use msedge. As in check-profile-ui.mjs the verification environment supplies
 * playwright-core. Every request is intercepted. No backend or real session is used.
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { existsSync, realpathSync, statSync } from "node:fs";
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
      await assertNavigation(page);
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
    await page.locator(".workspace-nav a[href$='/models']").click();
    await page.locator(".mp-section-nav a[href$='/rsi']").click();
    await page.locator(".rsi-plaza").waitFor();
    await assertNavigation(page);
    await page.locator(".workspace-nav button[aria-pressed=false]").click();
    await page.waitForURL(origin + (lang === "zh" ? "/en" : "/zh") + "/models/rsi");
    await assertNavigation(page);
    assert.deepEqual(errors, []);
    console.log("PASS", channel, width, lang, mode);
  } finally {
    await page.close();
  }
}

const browser = await chromium.launch({ channel, headless: true });
try {
  for (const args of [[320, "en", "online"], [390, "zh", "local"], [768, "en", "online"], [1366, "zh", "local"]]) {
    await check(browser, ...args);
  }
} finally {
  await browser.close();
}
