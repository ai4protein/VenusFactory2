/**
 * Regression test against a finished Vite build. Run from frontend/ with
 * playwright-core in the verification environment and Chrome or Edge installed.
 * Serve only the built site on loopback. Never visit a real backend or submit a job.
 */
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { existsSync, readFileSync, realpathSync, statSync } from "node:fs";
import { extname, resolve, sep } from "node:path";
import assert from "node:assert/strict";

const { chromium } = createRequire(import.meta.url)("playwright-core");
const channel = process.argv[2] ?? "chrome";
assert(["chrome", "msedge"].includes(channel));
const exhaustive = process.argv[3] === "--all";
assert(process.argv.length <= 3 || (process.argv.length === 4 && exhaustive));
const dist = realpathSync("dist");
const reference = JSON.parse(readFileSync("tests/fixtures/structural/native-bits.json"));
const registry = JSON.parse(readFileSync("src/profiles/registry.json"));
const catalog = JSON.parse(readFileSync("public/assets/pfam.json"));
let pageSize;
let legacyGuide = false;
const mime = {
  ".js": "text/javascript", ".html": "text/html", ".css": "text/css", ".json": "application/json", ".csv": "text/csv",
  ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2", ".ico": "image/x-icon",
};
const fixtures = new Map(Object.entries({
  "/api/runtime-config": { mode: "online", workspace_enabled: false },
  "/api/model-platform/catalog": { items: [], registered: 0, total: 0, categories: {}, unavailable_sources: [] },
  "/api/models": { models: [] },
  "/api/quota": { total: 100, remaining: 80 },
  "/api/report/jobs": { jobs: [] },
  "/api/chat/sessions": { sessions: [] },
}));
const posts = [], errors = [];
let omitBytes = false;
let loads = 0;
const server = createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");
  const name = url.pathname;
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "GET") {
    posts.push(name);
    return res.writeHead(405).end();
  }
  if (fixtures.has(name)) {
    res.setHeader("Content-Type", "application/json");
    return res.end(JSON.stringify(fixtures.get(name)));
  }
  if (/^\/manual-docs\/(zh|en)\/models\.md$/.test(name)) {
    const lang = name.split("/")[2];
    const source = readFileSync("../docs/manual/" + lang + "/models.md", "utf8");
    res.setHeader("Content-Type", "text/markdown;charset=utf-8");
    // Exercise both stock versions served independently of the Vite build.
    if (legacyGuide) return res.end(readFileSync("tests/fixtures/structural/manual-" + lang + ".md"));
    return res.end(source.replace(/^## [^\n]*Pfam[^\n]*\n[\s\S]*?(?=^## )/m, ""));
  }
  const spa = /^\/(?:zh|en)\/(?:models(?:\/profiles)?|manual\/models)?$/.test(name);
  const file = resolve(dist, spa ? "index.html" : "." + name);
  if (!file.startsWith(dist + sep) || !existsSync(file) || realpathSync(file) !== file ||
      !statSync(file).isFile()) return res.writeHead(404).end();
  res.setHeader("Content-Type", mime[extname(file)] ?? "application/octet-stream");
  const bytes = readFileSync(file);
  if (/^\/assets\/panel-[\w-]+\.bin$/.test(name)) {
    loads++;
    if (omitBytes) return res.end(bytes.subarray(0, 32));
  }
  return res.end(bytes);
});

async function checkSearch(page, url) {
  const search = page.locator(".pf-search input");
  for (const term of ["PF00041", "PF99999", "PF00125", "PF00041"]) {
    for (const paste of [false, true]) {
      await page.goto(url);
      if (paste) await search.fill(term);
      else await search.pressSequentially(term, { delay: 4 });
      // No wait here. The final keystroke used to race the URL transition.
      await page.keyboard.press("Enter");
      await page.waitForFunction(q => {
        const params = new URL(location.href).searchParams;
        if (params.get("q") !== q || document.querySelector(".pf-search input")?.value !== q) return false;
        if (q === "PF99999") return !params.has("profile") && !!document.querySelector(".pf-unavailable");
        return params.get("profile") === q && document.activeElement?.id === "pf-example"
          && document.querySelector(".pf-accession code")?.textContent.startsWith(q + ".");
      }, term);
    }
  }
  await page.goto(url);
  await search.pressSequentially("P02751", { delay: 3 });
  await page.locator(".pf-list button").filter({ hasText: "PF00041" }).click();
  const active = id => document.querySelector(".pf-accession code")?.textContent.startsWith(id + ".")
    && document.querySelector("#pf-example")?.value === "P02751";
  await page.waitForFunction(active, "PF00041");
  await page.goBack();
  await page.waitForFunction(active, "PF00040");
  await page.goForward();
  await page.waitForFunction(active, "PF00041");
  await page.locator(".pf-controls button").click();
  await page.waitForFunction(size => document.querySelectorAll(".pf-list button").length === size
    && document.activeElement?.type === "search", pageSize);
  await page.locator(".pf-list button").first().focus();
  for (const [key, index] of [["End", catalog.count-1], ["ArrowUp", catalog.count-2], ["Home", 0], ["ArrowDown", 1]]) {
    await page.keyboard.press(key);
    await page.waitForFunction(id => {
      const selected = document.querySelector('.pf-list button[aria-pressed="true"]');
      return selected === document.activeElement && selected.querySelector("code")?.textContent === id;
    }, catalog.profiles[index].id);
  }
  await page.keyboard.press("Tab");
  await page.waitForFunction(() => document.activeElement === document.querySelector(".pf-pagination button:last-child"));
  await page.keyboard.press("Tab");
  await page.waitForFunction(() => document.activeElement.id === "pf-example");
}

async function checkRun(page, url) {
  await page.goto(url + "?profile=PF00041&entry=P02751");
  const i = registry.profiles.findIndex(x => x.id === "PF00041");
  const profile = registry.profiles[i];
  const run = page.locator(".pf-run .pf-action");
  omitBytes = true;
  await run.click();
  await page.locator(".pf-form [role=alert]").waitFor();
  assert.equal(await page.locator(".pf-output").count(), 0);
  omitBytes = false;
  await run.click();
  await page.locator(".pf-output").waitFor();
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  await checkScores(page, registry, profile, reference[i]);
}

async function checkScores(page, source, profile, scores) {
  const [download] = await Promise.all([
    page.waitForEvent("download"), page.locator(".pf-output-head button").click(),
  ]);
  const rows = readFileSync(await download.path(), "utf8").trimEnd().split(/\r?\n/).slice(1);
  assert.equal(download.suggestedFilename(), profile.version + "-human-reference.csv");
  assert.equal(rows.length, source.examples.length);
  rows.forEach((line, j) => {
    const ref = source.examples[j];
    assert.deepEqual(line.split(","), [
      profile.version, ref.id, ref.gene, scores[j].toFixed(6),
      profile.references.includes(ref.id) ? "present" : "not_listed", source.sha256,
    ]);
  });
  await download.delete();
}

async function checkProfile(page, url, source, profile, scores) {
  const ref = profile.references[0];
  const j = source.examples.findIndex(x => x.id === ref);
  assert.notEqual(j, -1);
  await page.goto(url + "?profile=" + profile.id + "&entry=" + ref);
  assert.equal(await page.locator(".pf-accession code").textContent(), profile.version);
  assert.equal(await page.locator("#pf-example").inputValue(), ref);
  const before = loads;
  await page.locator(".pf-run button").click();
  await page.locator(".pf-output").waitFor();
  assert.equal(loads, before + 1);
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  const values = page.locator(".pf-scores dd");
  const sorted = [...scores].sort((a, b) => a - b);
  const mid = Math.floor(scores.length / 2);
  const median = scores.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  const rank = 1 + scores.filter(v => v > scores[j]).length;
  assert.equal(await values.nth(0).textContent(), scores[j].toFixed(2) + " bits");
  assert.equal(await values.nth(1).textContent(), median.toFixed(2) + " bits");
  assert((await values.nth(2).textContent()).startsWith(rank + " / " + scores.length));
  await checkScores(page, source, profile, scores);
}

async function checkRelease(page, url, panel, all) {
  const original = panel.panel === "original";
  const source = original ? registry : JSON.parse(readFileSync("src/profiles/panels/" + panel.panel + ".json"));
  const bits = original ? reference : JSON.parse(readFileSync("tests/fixtures/structural/" + panel.panel + ".json"));
  const count = all ? source.profiles.length : 1;
  assert.equal(source.profiles.length, panel.profiles);
  assert.equal(source.examples.length, panel.references);
  for (let i = 0; i < count; i++) {
    const profile = source.profiles[i];
    try {
      await checkProfile(page, url, source, profile, bits[i]);
    } catch (error) {
      console.error("Profile failed", profile.id, panel.panel);
      throw error;
    }
    if (all) console.log("CHECKED", profile.id, panel.panel, bits[i].length);
  }
  const outside = registry.examples.find(x => !source.examples.some(y => y.id === x.id));
  if (outside) {
    await page.goto(url + "?profile=" + source.profiles[0].id + "&entry=" + outside.id);
    await page.locator(".pf-unavailable").waitFor();
    assert.equal(await page.locator(".pf-run").count(), 0);
  }
}

async function checkCatalog(page, url) {
  await page.goto(url);
  const [download] = await Promise.all([page.waitForEvent("download"), page.locator('.pf-meta a[download$=".json"]').click()]);
  assert.deepEqual(JSON.parse(readFileSync(await download.path())), catalog);
  await download.delete();
  const [sheet] = await Promise.all([
    page.waitForEvent("download"), page.locator('.pf-meta a[download$=".csv"]').click(),
  ]);
  assert.equal(sheet.suggestedFilename(), "venusfactory-pfam.csv");
  assert.deepEqual(readFileSync(await sheet.path()), readFileSync("public/assets/pfam.csv"));
  await sheet.delete();
  const topic = page.locator(".pf-topic");
  for (const key of Object.keys(catalog.groups)) {
    const expected = catalog.profiles.filter(p => p.group === key);
    await topic.selectOption(key);
    await page.waitForFunction(n => document.querySelector(".pf-controls [role=status]")?.textContent.startsWith(n + " /"), expected.length);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    if (expected.length) assert.equal(await page.locator(".pf-accession code").textContent(), expected[0].version);
  }
  await page.locator(".pf-controls button").click();
  const first = catalog.profiles[0].id;
  const second = catalog.profiles[pageSize].id;
  await page.locator(".pf-pagination button").last().click();
  await page.waitForFunction(k => document.querySelector(".pf-row-id code")?.textContent === k, second);
  await page.locator(".pf-list button").first().focus();
  await page.keyboard.press("ArrowUp");
  await page.waitForFunction(k => document.activeElement?.querySelector("code")?.textContent === k, catalog.profiles[pageSize-1].id);
  await page.keyboard.press("ArrowDown");
  await page.waitForFunction(k => document.activeElement?.querySelector("code")?.textContent === k, second);
  await page.locator(".pf-pagination button").first().click();
  await page.waitForFunction(k => document.querySelector(".pf-row-id code")?.textContent === k, first);
}

let browser;
try {
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const origin = "http://127.0.0.1:" + server.address().port;
  browser = await chromium.launch({ channel, headless: true, args: ["--disable-background-networking", "--disable-sync"] });
  for (const [lang, width] of [["zh", 1366], ["en", 320], ["zh", 390], ["en", 1440]]) {
    const page = await browser.newPage({
      serviceWorkers: "block", viewport: { width, height: 860 }, hasTouch: width < 500,
      reducedMotion: "reduce", locale: lang === "zh" ? "zh-CN" : "en-US",
    });
    page.setDefaultTimeout(18000);
    page.on("pageerror", e => errors.push(e.message));
    await page.route("**/*", route => {
      const request = route.request();
      if (request.method() !== "GET") posts.push(request.method());
      return request.method() === "GET" && new URL(request.url()).origin === origin
        ? route.continue() : route.abort();
    });
    const base = origin + "/" + lang;
    const url = base + "/models/profiles";
    const before = loads;
    await page.goto(base + "/");
    await page.locator('[data-metric="profiles"]').click();
    await page.locator("#pf-example").waitFor();
    assert.equal(new URL(page.url()).pathname, "/" + lang + "/models/profiles");
    pageSize = await page.locator(".pf-list button").count();
    assert(pageSize > 0 && pageSize < catalog.count);
    await checkSearch(page, url);
    assert.equal(loads, before);
    await checkRun(page, url);
    assert.equal(loads, before + 2);
    await checkCatalog(page, url);
    assert.equal(loads, before + 2);
    const all = exhaustive && width === 1440;
    for (const release of catalog.releases.slice(all ? 0 : 1)) await checkRelease(page, url, release, all);
    await page.goto(base + "/models");
    await page.locator(".mp-search input").pressSequentially("PF00041", { delay: 3 });
    await page.locator('.px-profile-hit[href*="PF00041"]').waitFor();
    // A search that only matches profiles leaves the server grid at zero height.
    await page.locator(".mp-catalog [aria-busy=false]").waitFor({ state: "attached" });
    assert.equal(await page.locator(".mp-empty").count(), 0);
    assert.equal(await page.locator(".px-summary [role=status]").textContent(),
      lang === "zh" ? "1 个 Pfam 模型" : "1 Pfam profile");
    assert.equal(await page.locator(".px-profile-results code").textContent(), "PF00041");
    assert((await page.locator(".px-profile-results small").textContent()).includes("229"));
    const recommendation = page.locator(".px-profile-hit");
    assert.ok(await recommendation.evaluate(node => {
      const [label, arrow] = Array.from(node.children, x => x.getBoundingClientRect());
      return node.scrollWidth <= node.clientWidth && arrow.left > label.right &&
        arrow.top >= label.top - 1 && arrow.bottom <= label.bottom + 1;
    }), "the arrow stays alongside the recommendation");
    await recommendation.click();
    await page.waitForFunction(() => document.querySelector(".pf-accession code")?.textContent.startsWith("PF00041."));
    await page.goto(base + "/models");
    const search = page.locator(".mp-search input");
    await search.fill("PF99999");
    await page.locator(".mp-empty h2").waitFor();
    assert.equal(await page.locator(".px-profile-hit").count(), 0);
    assert.equal(await page.locator(".mp-empty h2").textContent(),
      lang === "zh" ? "服务端目录没有匹配项" : "No matches in the server catalog");
    await search.fill("Pfam");
    await page.locator(".px-profile-all").waitFor();
    assert.equal(await page.locator(".px-profile-results code").count(), 3);
    assert((await page.locator(".px-profile-all").textContent()).includes(String(catalog.count)));
    await page.locator(".px-profile-all").click();
    await page.locator("#pf-example").waitFor();
    assert.equal(new URL(page.url()).searchParams.get("q"), "Pfam");
    legacyGuide = width >= 500;
    await page.goto(base + "/manual/models");
    await page.getByRole("heading", { name: /Pfam/ }).waitFor();
    await page.getByText(lang === "zh" ? /不同参考集的记录/ : /Other panels have different records/).waitFor();
    assert.deepEqual(posts, []);
    assert.deepEqual(errors, []);
    await page.close();
    console.log("PASS", channel, lang, width, catalog.count, "profiles, search, filters, keyboard, failure, all panels, CSV and manual");
  }
} finally {
  await browser?.close();
  server.closeAllConnections();
  server.close();
}
