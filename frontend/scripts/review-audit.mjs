/** Audit exported local UI preferences with Node 24. No browser, services or credentials. */
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { PROTOCOL, recommend, replay } from "../src/lib/reviewLearning.ts";

const sequentialId = i => (i + 1).toString(16).padStart(64, "0");

export function audit(record) {
  const { mode, events } = record;
  assert.equal(record.protocol, PROTOCOL);
  const state = replay(mode, events);
  // Recompute decisions. Never use an exported table or score as authority.
  assert.deepEqual(record, {
    protocol: PROTOCOL, mode, events, version: state.version, history: state.history, rollbacks: state.rollbacks,
  });
  const summary = {
    mode, votes: state.votes, version: state.version, batches: state.history.length, pending: state.pending,
    restores: state.rollbacks.length, interruptedVotes: state.rollbacks.reduce((s, r) => s + r.discarded, 0),
    accepted: 0, no_candidate: 0, lost: 0, tie: 0, tests: 0, initialHits: 0, deployedHits: 0, lostChoices: 0,
  };
  const proposals = [];
  let held = [], step = 0;
  for (const [i, row] of events.entries()) {
    if ("restore" in row) { held = []; continue; }
    assert.equal(row.id, sequentialId(i), "Expected anonymized export IDs");
    held.push(row);
    if (held.length < 12) continue;
    const decision = state.history[step++];
    summary[decision.reason]++;
    summary.tests += 3;
    summary.initialHits += decision.baseline;
    // Count the incumbent, even if the candidate subsequently wins.
    summary.deployedHits += decision.future.before;
    summary.lostChoices += decision.future.lost;
    if (decision.reason === "lost") {
      // Materialize the context sequence, never executable source or raw IDs.
      const prefix = events.slice(0, i + 1);
      const parent = replay(mode, prefix.slice(0, -3));
      const protect = held.slice(-3).flatMap((e, j) => recommend(parent, e) === e.choice ? [j] : []);
      const observations = prefix.map(e => "restore" in e ? [e.restore] : [e.phase, e.repeat, e.views.length, e.choice]);
      const fixture = { protocol: PROTOCOL, mode, observations, protect };
      verifyCase(fixture);
      proposals.push(fixture);
    }
    held = [];
  }
  return { summary, proposals };
}

// Re-run the actual current learner. A new method may correct more choices,
// but must preserve every previously correct choice in the reviewed panel.
export function verifyCase(fixture) {
  const { mode, observations, protect } = fixture;
  assert.deepEqual(fixture, { protocol: PROTOCOL, mode, observations, protect });
  assert.ok(Array.isArray(observations) && observations.length >= 12 && observations.length <= 1200);
  const events = observations.map((r, i) => {
    assert.ok(Array.isArray(r));
    if (r.length === 1) return { restore: r[0] };
    assert.ok(r.length === 4 && [2, 3].includes(r[2]));
    return { id: sequentialId(i), phase: r[0], repeat: r[1], views: ["overview", "activity", "files"].slice(0, r[2]), choice: r[3] };
  });
  const state = replay(mode, events);
  assert.ok(state.history.length && state.pending === 0);
  assert.ok(!events.slice(-12).some(e => "restore" in e));
  assert.ok(Array.isArray(protect) && protect.length > 0 && new Set(protect).size === protect.length);
  for (const index of protect) {
    assert.ok([0, 1, 2].includes(index));
    const row = events[events.length - 3 + index];
    assert.equal(recommend(state, row), row.choice, "Previously correct review choice regressed");
  }
  const final = state.history.at(-1);
  if (final.accepted) assert.ok(final.future.lost === 0 && final.future.gained > 0);
}

if (import.meta.main) {
  const [file, option, dir] = process.argv.slice(2);
  if (!file || process.argv.length !== (option ? 5 : 3) || (option && option !== "--propose")) {
    throw new Error("Usage: node frontend/scripts/review-audit.mjs export.json [--propose new-directory]");
  }
  const info = statSync(file);
  assert.ok(info.isFile() && info.size <= 2_000_000);
  const { summary, proposals } = audit(JSON.parse(readFileSync(file, "utf8")));
  console.log(JSON.stringify(summary, null, 2));
  if (dir) {
    // Never install proposals into the reviewed catalogue.
    mkdirSync(dir, { mode: 0o700 });
    for (const proposal of proposals) {
      const data = JSON.stringify(proposal) + "\n";
      const hash = createHash("sha256").update(data).digest("hex");
      writeFileSync(join(dir, proposal.mode + "-" + hash.slice(0, 16) + ".json"), data, { mode: 0o600, flag: "wx" });
    }
  }
}
