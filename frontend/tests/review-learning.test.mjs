import { test } from "node:test";
import assert from "node:assert/strict";
import { replay, recommend, PROTOCOL } from "../src/lib/reviewLearning.ts";
import { audit, verifyCase } from "../scripts/review-audit.mjs";

const views = ["overview", "activity", "files"];
function row(i, choice, phase = "active", repeat = true) {
  return { id: (i + 1).toString(16).padStart(64, "0"), phase, repeat, views, choice };
}
function exported(events) {
  const mode = "scientist";
  const { version, history, rollbacks } = replay(mode, events);
  return { mode, protocol: PROTOCOL, version, history, rollbacks, events };
}
const batch = (offset, first, last = first) => Array.from({ length: 12 }, (_, i) => row(offset + i, i < 9 ? first : last));

test("future labels can veto a frozen candidate but cannot alter selection or the next support", () => {
  const winning = batch(0, "files");
  const rejected = batch(0, "files", "overview");
  const a = replay("scientist", winning);
  const b = replay("scientist", rejected);
  assert.deepEqual(a.history[0].trials, b.history[0].trials);
  assert.equal(a.history[0].selected, b.history[0].selected);
  assert.equal(a.version, 1);
  assert.equal(b.version, 0);
  assert.equal(b.history[0].future.lost, 3);
  assert.equal(replay("scientist", winning.slice(0, 11)).version, 0);
  const second = batch(12, "activity");
  const resumed = replay("scientist", [...rejected, ...second]);
  assert.deepEqual(resumed.table, replay("scientist", second).table);
  assert.equal(resumed.history[1].parent, 0);
});

test("a later Scientist round can change the grouping rule without dropping the old context", () => {
  const first = batch(0, "files");
  const second = Array.from({ length: 12 }, (_, i) => {
    const waiting = i % 2 === 0;
    // The same status preference recurs in later iterations, which were
    // absent from development. An exact context table cannot generalize here.
    return row(12 + i, waiting ? "activity" : "overview", waiting ? "waiting" : "complete", i >= 6);
  });
  const state = replay("scientist", [...first, ...second]);
  assert.equal(state.version, 2);
  assert.deepEqual(state.history.map(h => h.parent), [0, 1]);
  const step = state.history[1];
  assert.equal(step.trials.some(t => t.memory === "lineage"), true);
  assert.notEqual(step.trials[step.selected].partition, state.history[0].trials[state.history[0].selected].partition);
  assert.equal(recommend(state, first[0]), "files");
  assert.equal(recommend(state, second[0]), "activity");
  assert.equal(recommend(state, second[10]), "activity");
  assert.equal(recommend(state, second[1]), "overview");
});

test("rejected improvements become data-only regression cases and cannot be counted as gains", () => {
  const stream = batch(0, "activity");
  stream.push(...batch(12, "files"));
  stream[23].choice = "activity";
  const record = exported(stream);
  const { summary, proposals } = audit(record);
  assert.equal(summary.accepted, 1);
  assert.equal(summary.deployedHits, 1);
  assert.equal(summary.tests, 6);
  assert.equal(summary.lost, 1);
  assert.equal(summary.lostChoices, 1);
  assert.equal(proposals.length, 1);
  const fixture = proposals[0];
  assert.deepEqual(fixture.protect, [2]);
  assert.ok(!JSON.stringify(fixture).includes("id"));
  verifyCase(fixture);
  assert.throws(() => verifyCase({ ...fixture, protect: [1] }));
  assert.throws(() => verifyCase({ ...fixture, protect: [] }));
  assert.throws(() => verifyCase({ ...fixture, instructions: "not accepted" }));
  const edited = structuredClone(record);
  edited.history[1].accepted = true;
  assert.throws(() => audit(edited));
  assert.throws(() => audit({ ...record, protocol: "future" }));
});

test("replay isolates modes and refuses invalid actions, duplicates and incomplete restore targets", () => {
  const event = row(0, "activity");
  for (const bad of [
    { ...event, id: "" }, { ...event, phase: "unknown" }, { ...event, repeat: 1 },
    { ...event, views: ["files", "activity"] }, { ...event, choice: "other" },
    { ...event, recordKey: "secret" }, { restore: "0" }, { restore: 0 }, { restore: 1 }, { restore: -1 },
  ]) assert.throws(() => replay("scientist", [bad]));
  for (const mode of ["agent", "researcher", "unknown"]) assert.throws(() => replay(mode, [event]));
  const events = [...batch(0, "files"), ...batch(12, "activity").slice(0, 10), { restore: 0 }];
  const restored = replay("scientist", events);
  assert.equal(restored.version, 0);
  assert.equal(restored.pending, 0);
  assert.equal(restored.rollbacks[0].discarded, 10);
  assert.throws(() => replay("scientist", [...events, events[18]]));
  const next = replay("scientist", [...events, ...batch(23, "activity")]);
  assert.equal(next.version, 2);
  assert.equal(next.history[1].parent, 0);
  assert.deepEqual(next.table, replay("scientist", batch(23, "activity")).table);
});
