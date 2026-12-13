// Synthetic navigation only. The journal sees a fresh in-memory browser per test.
import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
import test from "node:test";
import { MAX_EVENTS, recommend, replay } from "../src/lib/reviewLearning.ts";
import { exportReview, inspect, persistent, snapshot, subscribe, update } from "../src/lib/reviewJournal.ts";

function browser(t, { locks = true, crypto = webcrypto } = {}) {
  const rows = new Map();
  const storage = {
    getItem: key => rows.get(key) ?? null,
    setItem: (key, value) => rows.set(key, value),
    removeItem: key => rows.delete(key),
  };
  const queues = new Map();
  const manager = {
    request(key, work) {
      const result = (queues.get(key) ?? Promise.resolve()).then(work);
      queues.set(key, result.catch(() => undefined));
      return result;
    },
  };
  const window = new EventTarget();
  const replacements = { window, localStorage: storage, navigator: locks ? { locks: manager } : {}, crypto };
  for (const [name, value] of Object.entries(replacements)) {
    const original = Object.getOwnPropertyDescriptor(globalThis, name);
    Object.defineProperty(globalThis, name, { configurable: true, value });
    t.after(() => {
      if (original) Object.defineProperty(globalThis, name, original);
      else delete globalThis[name];
    });
  }
  return { rows, storage, window, queues };
}

const context = { phase: "complete", repeat: false, views: ["overview", "activity"] };
const enabled = value => ({ type: "enabled", value });
const vote = (recordKey, choice = "activity") => ({ type: "vote", recordKey, context, choice });
const clear = { type: "clear" };
const write = (mode, action) => update(mode, snapshot(mode), action);
const read = mode => inspect(mode, snapshot(mode));

test("opt-in, one vote per record and pause survive a reload without crossing modes", async t => {
  const { rows, queues } = browser(t);
  assert.equal(persistent(), true);
  const key = "session/PRIVATE/turn/42";
  assert.equal(await write("agent", vote(key)), "stale");
  assert.equal(rows.size, 0);
  assert.equal(await write("agent", enabled(true)), "saved");
  assert.equal(await write("agent", vote(key)), "saved");
  const original = snapshot("agent");
  assert.equal(original.includes(key), false);
  const reloaded = await import("../src/lib/reviewJournal.ts?second-page");
  assert.equal(reloaded.snapshot("agent"), original);
  const again = { ...vote(key, "overview"), context: { ...context, repeat: true } };
  assert.equal(await reloaded.update("agent", original, again), "duplicate");
  assert.equal(snapshot("agent"), original);
  assert.equal(await write("agent", enabled(false)), "saved");
  assert.equal(await write("agent", vote("later")), "stale");
  assert.equal(read("agent").state.votes, 1);
  assert.equal(await write("agent", enabled(true)), "saved");
  assert.equal(await write("agent", vote("later")), "saved");
  assert.equal(read("agent").state.votes, 2);
  assert.equal(snapshot("researcher"), null);
  assert.equal(await write("scientist", enabled(true)), "saved");
  assert.equal(await write("scientist", vote(key)), "saved");
  assert.notEqual(read("scientist").data.events[0].id, read("agent").data.events[0].id);
  assert.equal(queues.size, 2);
  const retained = snapshot("agent");
  const previousSalt = read("scientist").data.salt;
  assert.equal(await write("scientist", clear), "saved");
  assert.equal(snapshot("scientist"), null);
  assert.equal(snapshot("agent"), retained);
  await write("scientist", enabled(true));
  assert.notEqual(read("scientist").data.salt, previousSalt);
});

test("writers serialize per mode, stale clears fail, and only writes notify subscribers", async t => {
  const { window } = browser(t);
  let notices = 0;
  const unsubscribe = subscribe(() => notices++);
  await write("researcher", enabled(true));
  const prior = snapshot("researcher");
  const outcomes = await Promise.all(["a", "b"].map(k => update("researcher", prior, vote(k))));
  assert.deepEqual(outcomes, ["saved", "stale"]);
  assert.equal(await update("researcher", prior, clear), "stale");
  assert.equal(await write("researcher", vote("a")), "duplicate");
  assert.equal(read("researcher").state.votes, 1);
  assert.equal(notices, 2);
  window.dispatchEvent(new Event("storage"));
  assert.equal(notices, 3);
  unsubscribe();
  window.dispatchEvent(new Event("storage"));
  await write("researcher", vote("b"));
  assert.equal(read("researcher").state.votes, 2);
  assert.equal(notices, 3);
});

test("a reset while a record is being hashed cannot resurrect the old journal", async t => {
  const crypto = {
    getRandomValues: bytes => webcrypto.getRandomValues(bytes),
    subtle: {
      async digest(...args) {
        const hash = await webcrypto.subtle.digest(...args);
        rows.clear();
        return hash;
      },
    },
  };
  const { rows } = browser(t, { crypto });
  await write("scientist", enabled(true));
  assert.equal(await write("scientist", vote("late")), "stale");
  assert.equal(snapshot("scientist"), null);
  assert.equal(rows.size, 0);
});

test("restoring a Scientist version preserves rejected and unfinished votes in an anonymous export", async t => {
  browser(t);
  const mode = "scientist";
  await write(mode, enabled(true));
  // Adopt activity, reject an attempted return to overview, then freeze a third batch.
  for (let i = 0; i < 33; i++) {
    const choice = i < 12 || i >= 21 ? "activity" : "overview";
    const action = vote("PRIVATE/" + i, choice);
    action.context = { ...context, text: "PRIVATE note", filename: "PRIVATE.txt" };
    assert.equal(await write(mode, action), "saved");
  }
  const prior = read(mode);
  assert.deepEqual(prior.state.history.map(h => h.accepted), [true, false]);
  assert.equal(prior.state.frozen, true);
  assert.equal(recommend(prior.state, context), "activity");
  assert.equal(await write(mode, { type: "restore", version: 0 }), "saved");
  const current = read(mode);
  assert.equal(recommend(current.state, context), "overview");
  assert.equal(current.state.pending, 0);
  assert.equal(current.state.frozen, false);
  assert.equal(current.state.votes, 33);
  assert.deepEqual(current.state.rollbacks, [{ after: 2, from: 1, to: 0, discarded: 9 }]);
  assert.equal(await write(mode, vote("PRIVATE/32")), "duplicate");
  const raw = snapshot(mode);
  assert.doesNotMatch(raw, /PRIVATE/);
  await assert.rejects(write(mode, { type: "restore", version: 91 }));
  assert.equal(snapshot(mode), raw);
  const report = exportReview(mode, raw);
  assert.deepEqual(Object.keys(report).sort(), ["events", "history", "mode", "protocol", "rollbacks", "version"]);
  const json = JSON.stringify(report);
  assert.doesNotMatch(json, /PRIVATE/);
  assert.ok(!json.includes(current.data.salt));
  for (const event of current.data.events) if ("id" in event) assert.ok(!json.includes(event.id));
  assert.deepEqual(replay(mode, report.events), current.state);
  assert.deepEqual(report.history, current.state.history);
  assert.deepEqual(report.rollbacks, current.state.rollbacks);
  assert.equal(report.version, 0);
  assert.equal(await write(mode, { type: "restore", version: 1 }), "saved");
  assert.equal(recommend(read(mode).state, context), "activity");
});

test("invalid storage, duplicate keys, unsupported votes and failed writes never replace a valid history", async t => {
  const { rows, storage } = browser(t);
  await write("agent", enabled(true));
  const raw = snapshot("agent");
  const data = JSON.parse(raw);
  for (const invalid of [
    "{", " ".repeat(400001), '{"mode":"agent",' + raw.slice(1),
    JSON.stringify({ ...data, protocol: "old" }), JSON.stringify({ ...data, notes: [] }),
    JSON.stringify({ ...data, salt: "invalid" }), JSON.stringify({ ...data, enabled: 1 }),
    JSON.stringify({ ...data, events: [{ restore: 0 }] }),
  ]) {
    assert.throws(() => inspect("agent", invalid));
    assert.throws(() => exportReview("agent", invalid));
  }
  assert.throws(() => inspect("researcher", raw));
  for (const action of [vote(""), vote("x".repeat(1025)), vote("record", "files")]) {
    await assert.rejects(write("agent", action));
    assert.equal(snapshot("agent"), raw);
  }
  storage.setItem = () => { throw new Error("quota"); };
  await assert.rejects(write("agent", vote("record")), /quota/);
  assert.equal(snapshot("agent"), raw);
  rows.set(rows.keys().next().value, "{");
  await assert.rejects(write("agent", enabled(true)));
  assert.equal(snapshot("agent"), "{");
  assert.equal(await write("agent", clear), "saved");
  assert.equal(snapshot("agent"), null);
  storage.getItem = () => { throw new Error("denied"); };
  assert.throws(() => inspect("agent", snapshot("agent")));
  await assert.rejects(write("agent", enabled(true)));
  assert.equal(rows.size, 0);
});

test("a full history remains exportable without silently evicting old decisions", async t => {
  const { rows } = browser(t);
  await write("agent", enabled(true));
  const data = JSON.parse(snapshot("agent"));
  data.events = Array.from({ length: MAX_EVENTS }, (_, i) => ({
    ...context, choice: "overview", id: (i + 1).toString(16).padStart(64, "0"),
  }));
  const full = JSON.stringify(data);
  rows.set(rows.keys().next().value, full);
  assert.equal(await write("agent", vote("extra")), "full");
  assert.equal(snapshot("agent"), full);
  assert.equal(exportReview("agent", full).events.length, MAX_EVENTS);
  assert.equal(await write("agent", clear), "saved");
  assert.equal(snapshot("agent"), null);
});

for (const missing of ["locks", "subtle"]) {
  test("without " + missing + ", preferences live only in the current page", async t => {
    const { rows } = browser(t, {
      locks: missing !== "locks",
      crypto: missing === "locks" ? webcrypto : { getRandomValues: b => webcrypto.getRandomValues(b) },
    });
    assert.equal(persistent(), false);
    const mode = "scientist";
    assert.equal(snapshot(mode), null);
    await write(mode, enabled(true));
    assert.equal(await write(mode, vote("item")), "saved");
    assert.equal(await write(mode, vote("item")), "duplicate");
    assert.equal(read(mode).state.votes, 1);
    const reloaded = await import("../src/lib/reviewJournal.ts?reload=" + missing);
    assert.equal(reloaded.snapshot(mode), null);
    assert.equal(await write(mode, clear), "saved");
    assert.equal(snapshot(mode), null);
    assert.equal(rows.size, 0);
  });
}
