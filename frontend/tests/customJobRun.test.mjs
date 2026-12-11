import assert from "node:assert/strict";
import { setImmediate } from "node:timers/promises";
import test from "node:test";
import { createCustomJobRun, CustomJobUpdatesInterrupted, uploadCustomModelDatasetFile, uploadCustomModelPredictBatchFile } from "../src/lib/customModelApi.ts";

function mockJobs(t) {
  t.mock.method(globalThis, "fetch", async (url, options) => {
    if (url.endsWith("/session")) return Response.json({ ready: true });
    if (url.includes("/abort?")) {
      cancels.push(url);
      return cancelReply();
    }
    assert.match(url, /\/api\/custom-model\/(training|evaluation|predict)\/start$/);
    const { args } = JSON.parse(options.body);
    return new Response(new ReadableStream({
      start(controller) { streams.set(args.name, controller); }
    }), { headers: { "Content-Type": "text/event-stream" } });
  });
  const streams = new Map();
  const cancels = [];
  let cancelReply = () => Response.json({ aborted: true });
  return {
    cancels,
    onCancel(fn) { cancelReply = fn; },
    async emit(name, type, data) {
      const stream = streams.get(name);
      assert.ok(stream, "expected a submitted " + name);
      stream.enqueue(new TextEncoder().encode("event: " + type + "\ndata: " + JSON.stringify(data) + "\n\n"));
      await setImmediate();
    },
    disconnect(name) { streams.get(name).close(); }
  };
}

function view(task) {
  const phases = [], events = [];
  const run = createCustomJobRun(task, phase => phases.push(phase));
  return {
    run, phases, events,
    start(name) { return run.start({ name }, event => events.push(event)); },
    get phase() { return phases.at(-1); }
  };
}

globalThis.window = new EventTarget();

for (const task of ["training", "evaluation", "predict"]) {
  test(task + " cancels only the current view's confirmed job and waits for its terminal event", async t => {
    const server = mockJobs(t), first = view(task), second = view(task);
    const firstDone = first.start("first");
    await setImmediate();
    await server.emit("first", "start", { run_id: "one", job_number: "VF-001" });
    const secondDone = second.start("second");
    await second.run.cancel();
    await second.start("duplicate");
    assert.equal(second.phase, "submitting");
    assert.deepEqual(server.cancels, []);
    await setImmediate();
    await server.emit("second", "start", { run_id: "two", job_number: "VF-002" });
    await first.run.cancel();
    await first.run.cancel();
    assert.equal(first.phase, "cancelling");
    assert.equal(second.phase, "running");
    await server.emit("first", "start", { run_id: "two" });
    assert.equal(first.events.filter(event => event.type === "start").length, 1);
    await server.emit("first", "done", { run_id: "one", aborted: true, success: false });
    await firstDone;
    assert.equal(first.phase, "idle");
    assert.equal(first.events.at(-1).data.aborted, true);
    await first.run.cancel();
    await second.run.cancel();
    assert.deepEqual(server.cancels, [
      "/api/custom-model/" + task + "/abort?job_id=one",
      "/api/custom-model/" + task + "/abort?job_id=two",
    ]);
    await server.emit("second", "done", { run_id: "two", aborted: true, success: false });
    await secondDone;
    assert.equal(second.phase, "idle");
  });
}

test("late start, terminal and cancellation failure cannot update a replacement view", async t => {
  const server = mockJobs(t), page = view("predict");
  const previous = page.start("previous");
  await setImmediate();
  await server.emit("previous", "start", { run_id: "old" });
  const reply = Promise.withResolvers();
  server.onCancel(() => reply.promise);
  const cancel = page.run.cancel();
  await setImmediate();
  page.run.detach();
  const next = page.start("next");
  await setImmediate();
  await server.emit("next", "start", { run_id: "new" });
  reply.resolve(new Response("old cancellation failed", { status: 503 }));
  await cancel;
  await server.emit("previous", "start", { run_id: "old" });
  await server.emit("previous", "done", { run_id: "old" });
  await previous;
  assert.equal(page.phase, "running");
  assert.deepEqual(page.events.map(event => event.data.run_id), ["old", "new"]);
  await server.emit("next", "done", { run_id: "new", success: true });
  await next;
  assert.equal(page.phase, "idle");
});

test("failed cancellation remains retryable and detached input preparation never submits", async t => {
  const server = mockJobs(t), page = view("evaluation");
  const input = Promise.withResolvers();
  const skipped = page.run.start(() => input.promise, () => assert.fail("detached form received an event"));
  page.run.detach();
  input.resolve({ name: "detached" });
  await skipped;
  assert.equal(globalThis.fetch.mock.calls.length, 0);

  const result = page.start("eval");
  await setImmediate();
  await server.emit("eval", "start", { run_id: "evaluation 3" });
  server.onCancel(() => new Response("try again", { status: 503 }));
  await assert.rejects(page.run.cancel(), /try again/);
  assert.equal(page.phase, "running");
  server.onCancel(() => Response.json({ aborted: true }));
  await page.run.cancel();
  assert.equal(page.phase, "cancelling");
  assert.deepEqual(server.cancels, Array(2).fill("/api/custom-model/evaluation/abort?job_id=evaluation%203"));
  server.disconnect("eval");
  await assert.rejects(result, CustomJobUpdatesInterrupted);
  assert.equal(page.phase, "idle");
});

for (const [path, upload] of [
  ["/api/custom-model/upload", uploadCustomModelDatasetFile],
  ["/api/custom-model/predict/upload", uploadCustomModelPredictBatchFile],
]) {
  test(`a rejected ${path} shows the API detail and a new file can be uploaded`, async t => {
    const filenames = [];
    t.mock.method(globalThis, "fetch", async (url, options) => {
      if (url === "/api/runtime-config") return Response.json({ mode: "local" });
      if (url === "/api/custom-model/session") return Response.json({ ready: true });
      assert.equal(url, path);
      assert.equal(options.method, "POST");
      filenames.push(options.body.get("file").name);
      return filenames.length === 1
        ? Response.json({ detail: "File is missing a sequence column." }, { status: 422 })
        : Response.json({ file_path: "uploads/good.csv", columns: ["aa_seq", "label"] });
    });
    await assert.rejects(upload(new File(["label"], "bad.csv")), { message: "File is missing a sequence column." });
    const accepted = await upload(new File(["aa_seq,label"], "good.csv"));
    assert.equal(accepted.file_path, "uploads/good.csv");
    assert.deepEqual(filenames, ["bad.csv", "good.csv"]);
  });
}
