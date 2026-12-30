/** Run after npm run build. Intercept every request, including the explicit retry. */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { existsSync, realpathSync, statSync } from "node:fs";
import { resolve, sep } from "node:path";
const { chromium } = createRequire(import.meta.url)("playwright-core");
const channel = process.argv[2] || "chrome";
assert.ok(["chrome", "msedge"].includes(channel));
const base = "http://127.0.0.1:42716";
const dist = realpathSync("dist");
const sid = "a".repeat(32);
const url = "/api/chat/sessions/" + sid;
const binding = { harness: "deepseek-harness", model_id: "first" };
const models = ["first", "alternate"].map(id => ({
  id, model: id, label: id, ready: true, provider: "fixture", free: true, supports_tool_use: true,
}));

function options(paused) {
  return {
    default: { ...binding, model_id: paused ? "alternate" : "first" }, shared_default_model: "first",
    harnesses: [{ id: binding.harness, label: "DeepSeek Harness", ready: true, model_catalog: "shared" }],
    models: models.map((m, i) => ({ ...m, ready: !paused || i > 0 })),
    combinations: models.map((m, i) => ({ ...binding, model_id: m.id, ...(!i && paused
      ? { ready: false, reasons: ["upstream_rate_limited"], retry_after: 2 }
      : { ready: true, reasons: [] }) })),
  };
}

function snapshot(completed) {
  return {
    session_id: sid, chat_mode: "science_agent", engine: "deepseek-harness-agent",
    model_name: "first", created_at: "2026-01-01T00:00:00Z", event_cursor: completed ? "second:2" : "first:2",
    status: completed ? "completed" : "error", agent_failure_code: completed ? "" : "upstream_rate_limited",
    history: [{ role: "user", content: "Index check", turn_id: "one" },
      ...(completed ? [{ role: "assistant", content: "Index restored.", turn_id: "one" }] : [])],
    execution: { ...binding, model: "first", provider: "fixture", profile_sha256: "b".repeat(64) },
    agent_last_outcome: completed ? "completed" : "runtime_error",
    conversation_log: [], tool_executions: [], clarification_questions: [], plan: [], waiting_for: "",
  };
}

async function check(browser, lang, width, phase) {
  const page = await browser.newPage({ viewport: { width, height: 850 }, serviceWorkers: "block" });
  page.setDefaultTimeout(9500);
  const errors = [];
  let paused = phase === "restore", posts = 0, reads = 0, manual = false;
  let creates = 0, submissions = 0;
  const session = "/" + lang + "/agent/chat/" + sid;
  page.on("pageerror", err => errors.push(err.message));
  const api = new Map(Object.entries({
    "/api/runtime-config": {mode: "online", workspace_enabled: false},
    "/api/models": {models, default_model: "first", expert_model: "first"},
    "/api/quota": {enforced: true, mode: "online", limit: 3, remaining: 2, used: 1},
    [url + "/evidence"]: {enabled: false, steps: [], runs: []},
    "/api/chat/sessions": {sessions: []}, "/api/report/jobs": {items: [], total: 0},
    "/api/report/options": {online: true, models, default_model: "first", chapters: [], analyses: []},
  }));
  await page.route("**/*", async route => {
    const req = route.request(), { origin, pathname } = new URL(req.url());
    const method = req.method();
    if (origin === base && method === "GET") {
      if (pathname === "/api/chat/agent-execution-options") {
        reads++;
        return route.fulfill({ json: options(paused) });
      }
      if (pathname === url) {
        const body = snapshot(posts === 1);
        if (phase === "stale") Object.assign(body, {
          status: "idle", agent_last_outcome: "", agent_failure_code: "", history: [], execution: null,
        });
        return route.fulfill({ json: body });
      }
      if (api.has(pathname)) return route.fulfill({ json: api.get(pathname) });
      const file = resolve(dist, req.isNavigationRequest() ? "index.html" : "." + pathname);
      if (file.startsWith(dist + sep) && existsSync(file) && realpathSync(file) === file && statSync(file).isFile()) {
        return route.fulfill({ path: file });
      }
    }
    if (origin === base && method === "POST" && phase !== "restore" && !manual) {
      if (!creates && pathname === "/api/chat/sessions") {
        creates++;
        return route.fulfill({json: {session_id: sid, model_name: "first", created_at: snapshot(false).created_at}});
      }
      if (!submissions && pathname === url + "/messages/stream" && req.postDataJSON().execution?.model_id === "first") {
        submissions++;
        paused = true;
        if (phase === "stale") return route.fulfill({ status: 429, headers: { "Retry-After": "2" },
          json: { detail: {code: "AGENT_MODEL_RATE_LIMIT", message: "private provider text", retry_after: 2} } });
        const body = 'event: error\ndata: {"code":"upstream_rate_limited","message":"Model provider returned 429 (rate limited). Please try again later."}\n\n'
          + "event: state\ndata: " + JSON.stringify(snapshot(false)) + "\n\nevent: done\ndata: {}\n\n";
        return route.fulfill({ contentType: "text/event-stream", body });
      }
    }
    if (origin === base && method === "POST" && manual && !paused && !posts && pathname === url + "/messages/retry/stream") {
      posts++;
      const body = "event: state\ndata: " + JSON.stringify(snapshot(true)) + "\n\nevent: done\ndata: {}\n\n";
      return route.fulfill({ contentType: "text/event-stream", body });
    }
    errors.push(method + " " + pathname);
    return route.abort();
  });
  try {
    await page.goto(base + "/" + lang + "/agent/chat");
    const picker = page.locator('button[aria-label^="Agent LLM"]');
    await picker.waitFor();
    if (phase !== "restore") {
      assert.match(await picker.innerText(), /first/i);
      const box = page.locator(".composer textarea");
      await box.fill("Index check");
      await page.locator(".composer-send-btn").click();
      if (phase === "stale") {
        await page.getByText(lang === "zh" ? /未扣减对话额度/ : /allowance is unchanged/).first().waitFor();
        await page.waitForFunction(() => document.querySelector(".composer textarea")?.value === "Index check");
        await page.waitForFunction(() => document.querySelector(".composer-help")?.textContent.match(/限流|Rate limited/));
        assert.doesNotMatch(await page.locator("body").innerText(), /private provider text/);
        assert.equal(await page.locator(".chat-failed-turn").count(), 0);
        assert.ok(await page.locator(".composer-send-btn").isDisabled());
        assert.ok(await picker.isEnabled());
        await picker.click();
        await page.getByRole("option").filter({hasText:/alternate/i}).click();
        await page.waitForFunction(() => document.querySelector(".composer-send-btn")?.disabled === false);
        assert.equal(await box.inputValue(), "Index check");
        assert.match(await picker.innerText(), /alternate/i);
        assert.equal(submissions, 1);
        assert.equal(posts, 0);
        assert.deepEqual(errors, []);
        console.log("PASS", channel, lang, width, phase, "draft recovered without a retry");
        return;
      }
    } else {
      assert.match(await picker.innerText(), /alternate/i);
      await picker.click();
      const disabled = page.getByRole("option").filter({hasText:/first/i});
      await disabled.waitFor();
      assert.ok(await disabled.isDisabled());
      assert.match(await disabled.innerText(), lang === "zh" ? /限流/ : /rate limit/i);
      await page.keyboard.press("Escape");
      await page.goto(base + session);
    }
    const notice = page.locator(".chat-failed-turn");
    const retry = notice.locator("button");
    for (let step = 0; step < 2; step++) {
      if (step) await page.reload();
      await notice.waitFor();
      assert.match(await notice.innerText(), lang === "zh" ? /模型服务.*重试/ : /provider.*retry/i);
      await page.waitForFunction(() => document.querySelector(".composer-help")?.textContent.match(/限流|Rate limited/));
      assert.ok(await retry.isDisabled());
      assert.equal(await page.locator(".chat-toast").count(), 0);
      assert.equal(await page.locator(".chat-msg.user").count(), 1);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true);
    }
    const before = reads;
    paused = false;
    await page.waitForFunction(() => document.querySelector(".chat-failed-turn button")?.disabled === false);
    assert.ok(reads > before && posts === 0);
    assert.ok(await picker.isDisabled());
    assert.match(await picker.innerText(), /first/i);
    manual = true;
    await retry.click();
    await notice.waitFor({ state: "detached" });
    await page.getByText("Index restored.", {exact: true}).first().waitFor();
    await page.reload();
    await page.getByText("Index restored.", {exact: true}).first().waitFor();
    assert.equal(await page.locator(".chat-msg.user").count(), 1);
    assert.equal(submissions, phase === "stream" ? 1 : 0);
    assert.equal(posts, 1);
    assert.deepEqual(errors, []);
    console.log("PASS", channel, lang, width, phase, "reads", reads, "manual retries", posts);
  } finally { await page.close(); }
}
const browser = await chromium.launch({channel, headless: true});
try {
  for (const phase of ["stale", "stream", "restore"]) {
    for (const [lang, width] of [["en", 1366], ["zh", 390]]) await check(browser, lang, width, phase);
  }
} finally { await browser.close(); }
