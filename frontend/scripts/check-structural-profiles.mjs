/**
 * Full conformance run, separate from the quick unit suite.
 * The score table under tests/ is never imported by the application.
 */
import { readFileSync } from "node:fs";
import { performance } from "node:perf_hooks";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { openPanel } from "../src/profiles/scoring.ts";
import { registry, scoreFile, scoreSummary } from "../src/profiles/collection.ts";

const data = readFileSync(new URL("../src/profiles/panel.bin", import.meta.url));
const source = readFileSync(new URL("../tests/fixtures/structural/native-bits.json", import.meta.url));
const reference = JSON.parse(source.toString("utf-8"));
const started = performance.now();
const panel = await openPanel(Uint8Array.from(data).buffer);
assert.equal(reference.length, registry.profiles.length);
const cases = [];
let absolute = 0, changed = 0, comparisons = 0;
for (const [p, model] of registry.profiles.entries()) {
  const actual = panel(model.id);
  assert.equal(actual.length, registry.examples.length);
  assert.equal(actual.length, reference[p].length);
  const summary = scoreSummary(actual, 0);
  assert.equal(summary.bins.reduce((a,b) => a+b, 0), actual.length);
  assert.equal(scoreFile(model,actual).split("\r\n").length, actual.length + 2);
  for (const [i,x] of actual.entries()) {
    const delta = Math.abs(x - reference[p][i]);
    assert(Number.isFinite(delta));
    if (delta) {
      if (cases.length < 5) cases.push({id:model.id,i,delta});
      changed++;
    }
    absolute = Math.max(absolute, delta);
    comparisons++;
  }
}
const h = value => createHash("sha256").update(value).digest("hex");
console.log(JSON.stringify({
  profiles: registry.profiles.length, references: registry.examples.length,
  comparisons, changed, maximumAbsoluteDifference: absolute, cases,
  library:h(data), oracle:h(source), milliseconds: Math.round(performance.now() - started),
}));
assert.equal(comparisons, 22900);
assert.ok(absolute <= 0.00001, "reference disagreement");
