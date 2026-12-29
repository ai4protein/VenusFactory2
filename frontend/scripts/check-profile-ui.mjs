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
const dist = realpathSync("dist");
const reference = JSON.parse(readFileSync("tests/fixtures/structural/native-bits.json"));
const registry = JSON.parse(readFileSync("src/profiles/registry.json"));
const mime = {
  ".js": "text/javascript", ".html": "text/html", ".css": "text/css", ".json": "application/json",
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
    // An older deployment serves its original chapter separately from Vite.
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
  await page.waitForFunction(() => document.querySelectorAll(".pf-list button").length === 100
    && document.activeElement?.type === "search");
  await page.locator(".pf-list button").first().focus();
  for (const [key, index] of [["End", 99], ["ArrowUp", 98], ["Home", 0], ["ArrowDown", 1]]) {
    await page.keyboard.press(key);
    await page.waitForFunction(i => {
      const selected = document.querySelectorAll(".pf-list button")[i];
      return selected === document.activeElement && selected.getAttribute("aria-pressed") === "true";
    }, index);
  }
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
  const [download] = await Promise.all([
    page.waitForEvent("download"), page.locator(".pf-output-head button").click(),
  ]);
  assert.equal(download.suggestedFilename(), profile.version + "-human-reference.csv");
  const rows = readFileSync(await download.path(), "utf8").trimEnd().split(/\r?\n/).slice(1);
  assert.equal(rows.length, registry.examples.length);
  rows.forEach((line, j) => {
    const ref = registry.examples[j];
    assert.deepEqual(line.split(","), [
      profile.version, ref.id, ref.gene, reference[i][j].toFixed(6),
      profile.references.includes(ref.id) ? "present" : "not_listed", registry.sha256,
    ]);
  });
  await download.delete();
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
    await checkSearch(page, url);
    assert.equal(loads, before);
    await checkRun(page, url);
    assert.equal(loads, before + 2);
    await page.goto(base + "/models");
    await page.locator(".mp-search input").pressSequentially("PF00041", { delay: 3 });
    await page.locator(".px-profile-hit").waitFor();
    await page.locator(".mp-empty h2").waitFor();
    assert.equal(await page.locator(".mp-empty h2").textContent(),
      lang === "zh" ? "服务端目录没有匹配项" : "No matches in the server catalog");
    const recommendation = page.locator(".px-profile-hit");
    assert.ok(await recommendation.evaluate(node => {
      const [label, arrow] = Array.from(node.children, x => x.getBoundingClientRect());
      return node.scrollWidth <= node.clientWidth && arrow.left > label.right &&
        arrow.top >= label.top - 1 && arrow.bottom <= label.bottom + 1;
    }), "the arrow stays alongside the recommendation");
    await recommendation.click();
    await page.waitForFunction(() => document.querySelector(".pf-accession code")?.textContent.startsWith("PF00041."));
    await page.goto(base + "/manual/models");
    await page.getByRole("heading", { name: /Pfam/ }).waitFor();
    assert.deepEqual(posts, []);
    assert.deepEqual(errors, []);
    await page.close();
    console.log("PASS", channel, lang, width, "search, navigation, failure, CSV and legacy manual");
  }
} finally {
  await browser?.close();
  server.closeAllConnections();
  server.close();
}
