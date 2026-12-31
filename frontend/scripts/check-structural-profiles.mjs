/** Compare every release with native results. Test data stay outside the application. */
import { readFileSync } from "node:fs";
import { performance } from "node:perf_hooks";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { openPanel } from "../src/profiles/scoring.ts";
import { panels, profiles, scoreFile, scoreSummary } from "../src/profiles/collection.ts";
import checks from "../tests/fixtures/structural/panels.json" with { type: "json" };

const hash = value => createHash("sha256").update(value).digest("hex");
const started = performance.now();
let comparisons = 0, models = 0, largest = 0;
for (const { registry, key, asset } of panels) {
  const filename = key === "original" ? "native-bits" : key;
  const source = readFileSync(new URL("../tests/fixtures/structural/" + filename + ".json", import.meta.url), "utf8")
    .replaceAll("\r\n", "\n");
  const oracle = key === "original" ? "42f092d311860eeee9ce840be5c722de75b515119175c29a0de750bf3272ab2b" : checks[key].oracle;
  assert.equal(hash(source), oracle);
  const reference = JSON.parse(source);
  const score = await openPanel(Uint8Array.from(readFileSync(asset)).buffer, registry.profiles[0].id);
  assert.equal(reference.length, registry.profiles.length);
  let changed = 0, maximum = 0, count = 0;
  for (const [p, model] of registry.profiles.entries()) {
    const actual = score(model.id);
    assert.equal(actual.length, registry.examples.length);
    assert.equal(actual.length, reference[p].length);
    const summary = scoreSummary(actual, 0, registry.examples.length);
    assert.equal(summary.bins.reduce((a,b) => a+b, 0), actual.length);
    const csv = scoreFile(model, actual).split("\r\n");
    assert.equal(csv.length, actual.length + 2);
    for (const [i,x] of actual.entries()) {
      const delta = Math.abs(x - reference[p][i]);
      assert(Number.isFinite(delta) && delta <= 0.00001, [model.id, i, delta].join(" "));
      if (delta) changed++;
      const cells = csv[i + 1].split(",");
      assert.equal(cells[0], model.version);
      assert.equal(cells[1], registry.examples[i].id);
      assert.equal(cells[3], x.toFixed(6));
      assert.equal(cells[5], registry.sha256);
      maximum = Math.max(maximum, delta);
      count++;
    }
  }
  if (key === "original") assert.equal(count, 22900);
  assert.equal(count, registry.profiles.length * registry.examples.length);
  comparisons += count;
  models += registry.profiles.length;
  largest = Math.max(largest, maximum);
  console.log(JSON.stringify({ key, comparisons: count, changed, maximum, sha256: registry.sha256 }));
}
assert.equal(models, profiles.size);
console.log(JSON.stringify({ models, comparisons, maximumAbsoluteDifference: largest,
  milliseconds: Math.round(performance.now() - started) }));
