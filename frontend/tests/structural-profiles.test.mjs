import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import {
  examples as allReferences, initialReference, listPosition, matchProfiles, profileLink, profiles as allProfiles,
  profileTitle, profileTypes, referenceName, registry, scoreFile, scoreSummary, typeLabel,
} from "../src/profiles/collection.ts";
import { profileCatalog, profileDestination } from "../src/profiles/intro.ts";
import { includeProfileGuide } from "../src/lib/profileGuide.ts";
import { openPanel } from "../src/profiles/scoring.ts";
import { resultCount } from "../src/lib/catalogSearch.ts";
import { modelPlazaSection } from "../src/lib/modelPlazaNavigation.ts";
import labels from "../src/profiles/names.zh.json" with { type: "json" };
import papers from "../src/profiles/papers.json" with { type: "json" };

const data = readFileSync(new URL("../src/profiles/panel.bin", import.meta.url));
const oracle = readFileSync(new URL("./fixtures/structural/native-bits.json", import.meta.url), "utf8");
const native = JSON.parse(oracle);
const digest = value => createHash("sha256").update(value).digest("hex");
const load = () => openPanel(Uint8Array.from(data).buffer);
// Keep the original 100-model release pinned. The full library is
// checked independently by profile-releases.test.mjs.
const profiles = new Map(registry.profiles.map(x => [x.id, x]));
const examples = new Map(registry.examples.map(x => [x.id, x]));
const first = profiles.get("PF00125");
const fn3 = profiles.get("PF00041");
const count = examples.size;


test("the plaza uses the right count and unit for each model filter", () => {
  for (const [kind, singular, plural] of [
    ["tool", "tool", "tools"], ["model", "model variant", "model variants"],
    ["inference", "model variant", "model variants"], ["foundation", "model variant", "model variants"],
    ["", "result", "models & tools"],
  ]) {
    assert.equal(resultCount(1, kind, false), "1 " + singular);
    for (const n of [0, 2, 145]) assert.equal(resultCount(n, kind, false), n + " " + plural);
    assert.equal(resultCount(undefined, kind, false), "– " + plural);
  }
  assert.equal(resultCount(1, "", true), "1 条结果");
  assert.equal(resultCount(1, "tool", true), "1 个工具");
  assert.equal(resultCount(0, "model", true), "0 个模型版本");
});

test("public counts agree with the profile library and keep server variants separate", () => {
  assert.equal(profiles.size, 100);
  assert.equal(allProfiles.size, profileCatalog.count);
  assert.equal(registry.profiles.length, profiles.size);
  assert.equal(count, 229);
  assert.equal(profileCatalog.references, allReferences.size);
  assert.equal(registry.examples.length, count);
  assert.equal(profileCatalog.route, profileLink(""));
  assert.equal(modelPlazaSection("/zh" + profileCatalog.route), "profiles");
  assert.equal(modelPlazaSection("/en" + profileCatalog.route + "/"), "profiles");
});

test("the release contains distinct Pfam accessions, revisions and parameter sets", () => {
  for (const key of ["id", "version", "weightSha256", "parameterSha256", "article", "interpro"]) {
    assert.equal(new Set(registry.profiles.map(row => row[key])).size, profiles.size, key);
  }
  for (const p of profiles.values()) {
    assert.match(p.id, /^PF[0-9]{5}$/);
    assert.equal(p.version.split(".")[0], p.id);
    assert.match(p.version, /^PF[0-9]{5}\.[1-9][0-9]*$/);
    assert.match(p.interpro, /^IPR[0-9]{6}$/);
    assert.match(p.weightSha256, /^[0-9a-f]{64}$/);
    assert(p.width >= 20 && p.width <= 360 && Number.isInteger(p.width));
    assert(p.alignmentSize >= 10 && Number.isInteger(p.alignmentSize));
  }
});

test("entry type facets form a partition and both languages have names", () => {
  const counts = { domain: 71, family: 15, repeat: 11, coiled_coil: 2, conserved_site: 1 };
  assert.deepEqual(Object.keys(profileTypes).sort(), Object.keys(counts).sort());
  assert.deepEqual(Object.keys(labels).sort(), [...allProfiles.keys()].sort());
  for (const [type, n] of Object.entries(counts)) {
    const rows = matchProfiles("", type).filter(p => profiles.has(p.id));
    assert.equal(rows.length, n);
    assert.notEqual(typeLabel(type, true), typeLabel(type, false));
    for (const p of rows) {
      assert.equal(p.kind, type);
      assert.equal(profileTitle(p, false), p.label);
      assert.equal(profileTitle(p, true), labels[p.id]);
      assert(labels[p.id].trim());
      assert(matchProfiles(labels[p.id], type).includes(p));
    }
  }
});

test("citation links refer to papers, with separately recorded Pfam listings", () => {
  assert.equal(registry.method, "33125078");
  assert.equal(registry.interpro, "111.0");
  assert.equal(registry.uniprot, "2026_04");
  assert.deepEqual(Object.keys(papers).sort(), [...allProfiles.values()].map(p => p.article).sort());
  for (const p of profiles.values()) {
    assert.match(p.article, /^[1-9]\d*$/);
    assert(p.year <= 2021 && p.year > 1800);
    assert(p.citations >= 100 && Number.isInteger(p.citations));
    assert(papers[p.article].journal.trim());
    assert.equal(typeof papers[p.article].pfamListed, "boolean");
  }
  assert.equal(registry.profiles.filter(p => papers[p.article].pfamListed).length, 24);
});

test("public example labels are safe, short and distinct by accession", () => {
  for (const row of examples.values()) {
    assert.match(row.id, /^(?:[A-Z0-9]{6}|[A-Z0-9]{10})$/);
    assert.match(row.gene, /^[A-Za-z0-9][A-Za-z0-9_.-]*$/);
    assert(referenceName(row).trim());
    assert(!referenceName(row).includes("[Cleaved into:"));
  }
  assert.equal(referenceName(examples.get("O00468")), "Agrin");
  assert.equal(registry.examples.filter(x => x.gene === "TMPO").length, 2);
});

test("profile cross-references name known records exactly once per pair", () => {
  const linked = new Set();
  let n = 0;
  for (const row of profiles.values()) {
    assert(row.references.length);
    assert.equal(new Set(row.references).size, row.references.length);
    for (const id of row.references) {
      assert(examples.has(id));
      linked.add(id);
      n += 1;
    }
  }
  assert.equal(n, 307);
  assert.equal(linked.size, 186);
});

test("source accessions, versions, linked entries and PMIDs are directly searchable", () => {
  for (const p of profiles.values()) {
    for (const q of [p.id, p.version, p.interpro, p.article]) {
      assert.equal(matchProfiles(q.toLowerCase())[0], p);
    }
  }
  assert.equal(matchProfiles("  ＰＦ０００４１  ")[0], fn3);
  assert.equal(matchProfiles("纤连蛋白 fn3")[0], fn3);
  assert.equal(matchProfiles("Laminin-G-2")[0].id, "PF02210");
});

test("an exact reference search opens that record inside matching profiles", () => {
  for (const p of profiles.values()) {
    for (const id of p.references) {
      assert(matchProfiles(id).includes(p));
      assert.equal(initialReference(p, id.toLowerCase()), id);
    }
  }
  assert.equal(initialReference(fn3, "fn1"), "P02751");
  assert.equal(initialReference(fn3, ""), fn3.references[0]);
  assert.equal(initialReference(fn3, "unknown"), fn3.references[0]);
});

test("unknown queries cannot silently select a similar entry", () => {
  for (const q of ["PF99999", "PF00041.999", "constructor", "__proto__", "  ＿＿ＰＲＯＴＯ＿＿  ", "----", "IPR999999"]) {
    assert.equal(matchProfiles(q).length, 0);
  }
  assert.equal(matchProfiles("PF00041", "repeat").length, 0);
  assert.equal(matchProfiles("", "constructor").length, 0);
});

test("homepage reserves only explicit profile queries for the library", () => {
  for (const q of ["Pfam", "Pfam家族", "Pfam模型", "Pfam 模型库"]) assert.equal(profileDestination(q), profileCatalog.route);
  for (const q of ["PF00041", "PF00041.29", "IPR003961"]) {
    assert.equal(profileDestination(q), profileLink(q));
  }
  for (const q of ["", "FN1", "protein", "PF0004", "pF123456", "Pfamish"]) {
    assert.equal(profileDestination(q), undefined);
  }
  assert.equal(profileDestination("Pfam: FN1"), profileLink("FN1"));
});

test("profile links round-trip opaque searches without injecting extra parameters", () => {
  const q = "蛋白 &profile=PF00041#bad+name";
  const u = new URL(profileLink(q, first.id, first.references[0]), "https://example.org/");
  assert.equal(u.pathname, profileCatalog.route);
  assert.equal(u.searchParams.get("q"), q);
  assert.deepEqual(u.searchParams.getAll("profile"), [first.id]);
  assert.equal(u.searchParams.get("entry"), first.references[0]);
  assert(!u.hash);
  const long = new URL(profileLink("a".repeat(199) + "😀"), u);
  assert.equal(long.searchParams.get("q"), "a".repeat(199));
});

test("keyboard movement respects the filtered list and keeps the focus within bounds", () => {
  for (const [key, i, answer] of [
    ["ArrowDown", 0, 1], ["ArrowUp", 0, 0], ["ArrowDown", 99, 99],
    ["ArrowUp", 11, 10], ["Home", 23, 0], ["End", 23, 99],
  ]) assert.equal(listPosition(key, i, 100), answer);
  assert.equal(listPosition("ArrowDown", 0, 1), 0);
  assert.equal(listPosition("Home", 0, 0), undefined);
  assert.equal(listPosition("End", 1, 1), undefined);
  for (const key of ["Tab", "Escape", "Enter", " "]) assert.equal(listPosition(key, 1, 2), undefined);
});

test("parameter and reference blocks are contiguous, authentic and consume the whole file", () => {
  assert.equal(data.length, registry.bytes);
  assert.equal(digest(data), registry.sha256);
  assert.equal(registry.sha256, "41509c36d8e5320e43a1101de23562e0f9a56a002e5dfca2a6716e5710d6c7ae");
  let end = 0;
  for (const p of profiles.values()) {
    assert.equal(p.offset, end);
    end += 28 * 4 * p.width;
    assert.equal(digest(data.subarray(p.offset, end)), p.parameterSha256);
  }
  for (const ref of examples.values()) {
    assert.equal(ref.offset, end);
    assert(Number.isInteger(ref.length) && ref.length > 0 && ref.length <= 4200);
    const start = end + 12;
    const symbols = data.subarray(start, start + ref.length);
    assert(symbols.every(i => i < 20));
    const canonical = Array.from(symbols, i => "ACDEFGHIKLMNPQRSTVWY"[i]).join("");
    assert.equal(digest(canonical), ref.recordSha256);
    end = Math.ceil((start + ref.length) / 4) * 4;
  }
  assert.equal(end, data.length);
});

test("truncated, empty and extended bundles fail before use", async () => {
  for (const n of [0, 128, data.length - 1, data.length + 1]) {
    await assert.rejects(openPanel(new ArrayBuffer(n)), /Inconsistent/);
  }
});

test("a one-bit error in either block fails integrity verification", async () => {
  for (const offset of [0, registry.examples[0].offset + 12, data.length - 1]) {
    const bytes = Uint8Array.from(data);
    bytes[offset] ^= 1;
    await assert.rejects(openPanel(bytes.buffer), /Inconsistent/);
  }
});

test("only a registered accession resolves in an authenticated panel", async () => {
  const score = await load();
  for (const id of ["", null, undefined, "PF99999", "constructor", {}, first.version]) {
    assert.throws(() => score(id), /Inconsistent/);
  }
});

test("native fixture stays aligned to all reference rows", () => {
  assert.equal(digest(oracle.replaceAll("\r\n", "\n")), "42f092d311860eeee9ce840be5c722de75b515119175c29a0de750bf3272ab2b");
  assert.equal(native.length, profiles.size);
  for (const row of native) assert(row.length === count && row.every(Number.isFinite));
});

test("a real full-panel calculation agrees with the native reference and retains no output state", async () => {
  const score = await load();
  const i = registry.profiles.findIndex(r => r.id === "PF12661");
  assert.notEqual(i, -1);
  const result = score("PF12661");
  result.forEach((n, j) => assert(Math.abs(n - native[i][j]) < 1e-9));
  result[0] = 999;
  assert(Math.abs(score("PF12661")[0] - native[i][0]) < 1e-9);
});

test("ranks count strictly greater scores and identify ties without changing record order", () => {
  const values = Array.from({ length: count }, (_, i) => i % 3);
  const copy = [...values];
  const summary = scoreSummary(values, 1);
  assert.equal(summary.rank, 1 + values.filter(x => x === 2).length);
  assert.equal(summary.ties, values.filter(x => x === 1).length);
  assert.equal(summary.median, 1);
  assert.deepEqual(values, copy);
});

test("the histogram includes both endpoints and handles a constant panel", () => {
  const values = Array.from({ length: count }, (_, i) => i - 100);
  const first = scoreSummary(values, 0);
  const last = scoreSummary(values, count - 1);
  assert.equal(first.active, 0);
  assert.equal(last.active, last.bins.length - 1);
  assert.equal(last.bins.reduce((s, x) => s + x, 0), count);
  const same = scoreSummary(values.fill(-42), 1);
  assert.equal(same.bins[same.active], count);
  assert.equal(same.ties, count);
  assert.equal(same.rank, 1);
});

test("invalid selection or incomplete scores cannot be summarized or exported", () => {
  const valid = native[0];
  for (const index of [-1, count, 1.5, undefined]) assert.throws(() => scoreSummary(valid, index));
  for (const values of [[], valid.slice(1), Array(count), ...[NaN, Infinity, null, "2"].map(x => [x, ...valid.slice(1)])]) {
    assert.throws(() => scoreSummary(values, 1));
    assert.throws(() => scoreFile(first, values));
  }
});

test("CSV binds each score to its original accession, cross-reference state and release", () => {
  const csv = scoreFile(first, native[0]);
  const lines = csv.trimEnd().split("\r\n");
  assert.equal(lines.shift(), "profile,uniprot,gene,score_bits,pfam_cross_reference,panel_sha256");
  assert.equal(lines.length, count);
  lines.forEach((line, i) => {
    const ref = registry.examples[i];
    assert.deepEqual(line.split(","), [
      first.version, ref.id, ref.gene, native[0][i].toFixed(6),
      first.references.includes(ref.id) ? "present" : "not_listed", registry.sha256,
    ]);
  });
});

test("an older stock guide receives exactly the browser chapter and keeps local edits", async () => {
  for (const lang of ["en", "zh"]) {
    const body = readFileSync(new URL("../../docs/manual/" + lang + "/models.md", import.meta.url), "utf8");
    const guide = body.replaceAll("\r\n", "\n");
    const title = lang === "zh" ? "## 在浏览器中比较 Pfam 模型" : "## Compare Pfam profiles in the browser";
    const start = guide.indexOf(title);
    const end = guide.indexOf("\n## ", start + title.length);
    assert(start > 0 && end > start);
    const previous = guide.slice(0, start) + guide.slice(end + 1);
    assert(!previous.includes("PF00041"));
    assert.equal(await includeProfileGuide(previous, guide), guide);
    assert.equal(await includeProfileGuide(previous.replaceAll("\n", "\r\n"), guide), guide);
    assert.equal(await includeProfileGuide(guide, guide), guide);
    const oldGuide = readFileSync(new URL("./fixtures/structural/manual-" + lang + ".md", import.meta.url), "utf8").replaceAll("\r\n", "\n");
    assert.equal(await includeProfileGuide(oldGuide, guide), guide);
    assert.equal(await includeProfileGuide(oldGuide.replaceAll("\n", "\r\n"), guide), guide);
    const otherLang = lang === "en" ? "zh" : "en";
    const otherEdition = readFileSync(new URL("../../docs/manual/" + otherLang + "/models.md", import.meta.url), "utf8");
    assert.equal(await includeProfileGuide(oldGuide, otherEdition), oldGuide);
    for (const other of ["", "Custom", previous + "\nUpdated", oldGuide.replace("229", "230"), oldGuide + "Updates", guide + "Extra"]) {
      assert.equal(await includeProfileGuide(other, guide), other);
    }
    assert.equal(await includeProfileGuide(previous, "## No matching section"), previous);
  }
});
