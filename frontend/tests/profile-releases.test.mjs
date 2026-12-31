import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { test } from "node:test";
import { csvCell } from "../scripts/profile-csv.mjs";
import {
  examples, profiles, panels, matchProfiles, profileTitle, panelFor, scoreFile, scoreSummary,
} from "../src/profiles/collection.ts";
import { openPanel } from "../src/profiles/scoring.ts";
import { profileCatalog } from "../src/profiles/intro.ts";
import checks from "./fixtures/structural/panels.json" with { type: "json" };
import manifest from "../public/assets/pfam.json" with { type: "json" };
import names from "../src/profiles/names.zh.json" with { type: "json" };
import papers from "../src/profiles/papers.json" with { type: "json" };

const digest = data => createHash("sha256").update(data).digest("hex");
test("the public CSV and the command line cover every panel in the same order", () => {
  const cwd = new URL("../", import.meta.url);
  const fromCLI = execFileSync(process.execPath, ["scripts/export-profile-catalog.mjs"], {
    cwd, encoding: "utf8", maxBuffer: 8 * 1024 * 1024,
  }).replaceAll("\r\n", "\n");
  const hosted = readFileSync(new URL("public" + profileCatalog.csv, cwd), "utf8").replaceAll("\r\n", "\n");
  assert.equal(digest(hosted), digest(fromCLI));
  assert(hosted.startsWith("\ufeffpfam_version,name,"));
  const lines = hosted.trimEnd().split("\n").slice(1);
  assert.equal(lines.length, profiles.size);
  manifest.profiles.forEach((row, j) => {
    assert(lines[j].startsWith(row.version + ","));
    assert(lines[j].includes("https://venusfactory.bio/en" + row.page + ","));
    assert(lines[j].includes("https://venusfactory.bio/zh" + row.page + ","));
    assert(lines[j].includes(panelFor(row.id).registry.sha256));
    assert(lines[j].endsWith("," + row.panel));
  });
  for (const text of ["", "@value", "   =value", "+x", "-x", "foo\tbar", "two\nlines", "\0"]) {
    assert.throws(() => csvCell(text));
  }
  assert.equal(csvCell('alpha, "beta"'), '"alpha, ""beta"""');
});

test("download, landing page and runtime report the same authenticated library", () => {
  execFileSync(process.execPath, ["scripts/compile-profile-catalog.mjs"], { cwd: new URL("../", import.meta.url) });
  assert.deepEqual(manifest.profiles.map(p => p.id), [...profiles.keys()]);
  assert.equal(manifest.count, profiles.size);
  assert.equal(manifest.references, examples.size);
  assert.equal(profileCatalog.count, profiles.size);
  assert.equal(profileCatalog.references, examples.size);
  assert.equal(profileCatalog.panels, panels.length);
  assert.equal(profileCatalog.index, "/assets/pfam.json");
  assert.equal(manifest.releases.length, panels.length);
  assert.deepEqual(panels.slice(1).map(p => p.key), Object.keys(checks));
  assert.deepEqual([...profiles.keys()].sort(), Object.keys(names).sort());
  assert.deepEqual([...profiles.values()].map(p => p.article).sort(), Object.keys(papers).sort());
  for (const key of ["id", "version", "weightSha256", "parameterSha256", "article", "interpro"]) {
    assert.equal(new Set([...profiles.values()].map(row => row[key])).size, profiles.size, key);
  }
});

test("all public names, revisions, PMIDs and human cross-references are searchable", () => {
  for (const entry of manifest.profiles) {
    const model = profiles.get(entry.id);
    assert.equal(entry.version, model.version);
    assert.equal(entry.parameterSha256, model.parameterSha256);
    assert.deepEqual(entry.crossReferences, model.references.map(id => {
      const row = examples.get(id);
      return { id, gene: row.gene, label: row.label.split(" [Cleaved into:", 1)[0] };
    }));
    assert.equal(entry.zh, profileTitle(model, true));
    assert.equal(entry.label, profileTitle(model, false));
    assert.equal(entry.panel, panelFor(entry.id).key);
    assert.match(entry.version, /^PF[0-9]{5}\.[1-9][0-9]*$/);
    assert.match(entry.interpro, /^IPR[0-9]{6}$/);
    assert.match(entry.relatedPmid, /^[1-9]\d*$/);
    assert(model.citations >= 100 && Number.isInteger(model.citations) && model.year <= 2021 && model.year > 1800);
    assert(papers[entry.relatedPmid].journal.trim());
    assert.equal(typeof papers[entry.relatedPmid].pfamListed, "boolean");
    for (const q of [entry.id, entry.version, entry.interpro, entry.relatedPmid]) {
      assert.equal(matchProfiles(q)[0], model, q);
    }
    assert(entry.zh.trim() && matchProfiles(entry.zh, model.kind, entry.group).includes(model));
    assert.equal(new Set(model.references).size, model.references.length);
    for (const id of model.references) assert(matchProfiles(id).includes(model), id);
  }
});

for (const { key, asset, registry, references } of panels.slice(1)) {
  const data = readFileSync(asset);
  const first = registry.profiles[0];
  const expected = checks[key];
  const fixture = readFileSync(new URL("./fixtures/structural/" + key + ".json", import.meta.url), "utf8")
    .replaceAll("\r\n", "\n");
  const oracle = JSON.parse(fixture);
  test(key + " has complete, nonoverlapping parameter and reference records", () => {
    assert.equal(expected.weights, registry.sha256);
    assert.equal(expected.profiles, registry.profiles.length);
    assert.equal(expected.references, registry.examples.length);
    assert.equal(expected.references, references.size);
    assert.equal(registry.uniprot, "2026_04");
    assert.equal(registry.interpro, "111.0");
    assert.equal(registry.method, "33125078");
    assert.equal(data.length, registry.bytes);
    assert.equal(digest(data), registry.sha256);
    assert.equal(digest(fixture), expected.oracle);
    const source = new URL("../src/profiles/panels/" + key + ".json", import.meta.url);
    assert.equal(digest(readFileSync(source, "utf8").replaceAll("\r\n", "\n")), expected.metadata);
    let position = 0;
    for (const p of registry.profiles) {
      assert(p.width >= 20 && p.width <= 360 && Number.isInteger(p.width));
      assert(p.alignmentSize >= 10 && Number.isInteger(p.alignmentSize));
      assert.equal(position, p.offset);
      position += 112 * p.width;
      assert.equal(digest(data.subarray(p.offset, position)), p.parameterSha256);
      assert(p.references.length > 0 && p.references.every(id => references.has(id)));
    }
    for (const record of registry.examples) {
      assert.equal(position, record.offset);
      assert.match(record.id, /^[A-Z0-9]{6}(?:[A-Z0-9]{4})?$/);
      assert.match(record.gene, /^[A-Za-z0-9][A-Za-z0-9_.-]*$/);
      assert(record.length >= 100 && record.length <= 740);
      const start = position + 12;
      const bytes = data.subarray(start, start + record.length);
      assert(bytes.length === record.length && bytes.every(n => n < 20));
      const letters = Array.from(bytes, n => "ACDEFGHIKLMNPQRSTVWY"[n]).join("");
      assert.equal(digest(letters), record.recordSha256);
      position = Math.ceil((start + record.length) / 4) * 4;
    }
    assert.equal(position, registry.bytes);
    assert.equal(oracle.length, registry.profiles.length);
    assert(oracle.every(row => row.length === references.size && row.every(Number.isFinite)));
  });
  test(key + " rejects cross-panel data, stale bytes, unknown accessions and partial exports", async () => {
    const changed = Uint8Array.from(data);
    changed[1] ^= 1;
    await assert.rejects(openPanel(changed.buffer, first.id), /Inconsistent/);
    await assert.rejects(openPanel(Uint8Array.from(data).buffer, "PF00125"), /Inconsistent/);
    await assert.rejects(openPanel(Uint8Array.from(data).buffer, "__proto__"), /Inconsistent/);
    const run = await openPanel(Uint8Array.from(data).buffer, first.id);
    assert.throws(() => run("PF00125"), /Inconsistent/);
    assert.throws(() => scoreFile(first, oracle[0].slice(1)));
    const values = run(first.id);
    assert(values.every((v, i) => Math.abs(v - oracle[0][i]) < 1e-5));
    assert.equal(scoreSummary(values, 0, values.length).score, values[0]);
    assert.equal(scoreFile(first, values).split("\r\n").length, references.size + 2);
  });
}
