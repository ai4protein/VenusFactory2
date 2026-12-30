import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { readPublicCatalog, variantCount } from "../src/lib/platformCoverage.ts";
import { domains, isTask, tasks, plazaByTask, taskKey, taskLink, taskPurpose } from "../src/lib/modelTasks.ts";
import { kinds, modelPage, orderVariants, pageSize, plazaLink } from "../src/lib/supportedModels.ts";

const hosted = JSON.parse(readFileSync(new URL("../src/lib/hostedCatalog.json", import.meta.url)));
const rows = orderVariants(hosted.models);
const entry = (id, attrs = {}) => ({
  id, name: "Index " + id, category: "example", available: true, predictable: true,
  model_type: "pretrained", node_kind: "model", visibility: "public", source: "platform",
  ...attrs,
});
const page = items => ({ items, categories: {}, total: items.length, unavailable_sources: [] });

test("the dated catalog enumerates exactly the public variants counted on the home page", () => {
  assert.match(hosted.date, /^\d{4}-\d{2}-\d{2}$/);
  assert.deepEqual(Object.keys(hosted.models).sort(), [...kinds].sort());
  assert.equal(rows.length, variantCount(hosted.counts));
  assert.equal(rows.filter(x => x.enabled).length, hosted.counts.enabled);
  for (const kind of kinds) {
    assert.equal(hosted.models[kind].length, hosted.counts[kind]);
    for (const m of hosted.models[kind]) {
      assert.deepEqual(Object.keys(m).sort(), ["category", "enabled", "name"]);
      assert.match(m.category, /^[a-z][a-z0-9_-]{0,63}$/);
      assert.equal(typeof m.enabled, "boolean");
      assert.ok(m.name.trim() && m.name.length <= 200);
      if (kind === "foundation") assert.equal(m.enabled, false);
    }
  }
});

test("all variants are reachable once in every relevant filter without overwriting similar names", () => {
  for (const group of ["all", "enabled", ...Object.keys(domains)]) {
    const expected = rows.filter(row => group === "all" || (group === "enabled" ? row.enabled : tasks[row.task].domain === group));
    const { pages, total } = modelPage(rows, "", group, 0);
    assert.equal(total, expected.length);
    assert.equal(pages, Math.ceil(total / pageSize));
    const collected = [];
    for (let n = 0; n < pages; n++) {
      const part = modelPage(rows, "", group, n);
      assert.equal(part.start, n * pageSize);
      assert.ok(part.visible.length && part.visible.length <= pageSize);
      collected.push(...part.visible);
    }
    assert.deepEqual(collected, expected);
    assert.equal(modelPage(rows, "", group, 9999).index, Math.max(0, pages - 1));
  }
});

test("refresh and snapshot discard utilities, identifiers and arbitrary extra fields", async () => {
  const result = await readPublicCatalog(async () => page([
    entry("a", { name: "  Index  ", description: "private notes", author_email: "example@example.invalid" }),
    entry("b", { node_kind: "tool" }), entry("c", { model_type: "tool" }),
    entry("d", { model_type: "foundation" }), entry("e", { model_type: "trained", available: false }),
    entry("f", { model_type: "finetuned", predictable: false }),
  ]));
  assert.deepEqual(result.models.pretrained, [{ name: "Index", category: "example", enabled: true }]);
  assert.deepEqual(result.counts, { foundation: 1, pretrained: 1, finetuned: 1, trained: 1, enabled: 1, tools: 2 });
  assert.equal(orderVariants(result.models).filter(row => row.enabled).length, 1);
  assert.doesNotMatch(JSON.stringify(result), /private notes|author_email|@|"id"|"description"/);
});

test("a private, malformed or missing second batch invalidates the entire projection", async () => {
  const batch = Array.from({ length: 100 }, (_, i) => entry(String(i)));
  for (const last of [[entry("100", { visibility: "private" })], [entry("100", { source: "community" })],
    [entry("100", { category: "<i>test</i>" })], [entry("100", { available: "yes" })], [entry("0")], [entry("100", { name: " " })], []]) {
    await assert.rejects(readPublicCatalog(async path => ({
      ...page(path.endsWith("offset=0") ? batch : last), total: 101,
    })));
  }
});

test("name search spans all pages and counts matches outside the current filter", () => {
  const selected = rows.at(-1);
  assert.ok(selected);
  const filtered = modelPage(rows, "  " + selected.name.toUpperCase() + "   ", "all", 0);
  assert.ok(filtered.visible.includes(selected));
  const synthetic = [
    { name: "Atlas · Small", kind: "finetuned", task: "solubility", enabled: true },
    { name: "Atlas · Medium", kind: "finetuned", task: "solubility", enabled: false },
  ];
  const other = modelPage(synthetic, "mEdIUm    atlas", "enabled", 10);
  assert.equal(other.total, 0);
  assert.equal(other.counts.all, 1);
  assert.equal(other.counts.protein, 1);
  assert.equal(other.index, 0);
  assert.deepEqual(modelPage([], "", "all", 0).visible, []);
});

test("each public model belongs to exactly one functional view in both directories", () => {
  const catalog = rows.map((row, i) => entry(String(i), { name: row.name, category: row.category,
    model_type: row.kind, predictable: row.enabled }));
  const groups = modelPage(rows, "", "all", 0).buckets;
  assert.equal([...groups.values()].flat().length, rows.length);
  const mixed = [
    ...catalog, entry("tool", { node_kind: "tool", category: "search" }),
    entry("legacy", { node_kind: "model", model_type: "tool", category: "function" }),
    entry("custom", { source: "community" }),
  ];
  const all = plazaByTask(mixed, "");
  assert.equal(new Set(all.visible.map(row => row.id)).size, mixed.length);
  assert.equal(all.count(""), mixed.length);
  assert.equal(all.count("tools-search"), 1);
  assert.equal(all.count("tools-function"), 1);
  assert.equal(all.count("shared"), 1);
  for (const [key, bucket] of groups) {
    assert.ok(isTask(key));
    assert.ok(tasks[key].purpose.every(t => t.length > 8));
    const url = new URL(taskLink(key), "https://example.invalid");
    assert.deepEqual(Object.fromEntries(url.searchParams), { source: "platform", kind: "model", task: key });
    assert.deepEqual(plazaByTask(mixed, key).visible.map(m => m.name), bucket.map(row => row.name));
    assert.equal(plazaByTask(catalog, key).count(key), bucket.length);
    assert.equal(all.count(key), bucket.length);
    assert.ok(bucket.every(row => taskKey(row.category, row.name, row.kind) === key));
    for (const label of tasks[key].label) {
      const scoped = modelPage(rows, label, "all", 0);
      assert.equal(scoped.buckets.get(key).length, bucket.length);
    }
    const enabled = new URL(taskLink(key, true), "https://example.invalid");
    assert.equal(enabled.searchParams.get("kind"), "inference");
  }
  assert.deepEqual(plazaByTask(catalog, "nonexistent").visible, []);
  assert.equal(isTask("constructor"), false);
});

test("dataset names, backbones and unknown families do not imply a function on their own", () => {
  assert.equal(taskKey("function", "ProtSolM · Example", "finetuned"), "solubility");
  assert.equal(taskKey("function", "ProtSolM · Example", "foundation"), "foundation");
  assert.equal(taskKey("function", "ProtSolM-new", "trained"), "other");
  assert.equal(taskKey("custom", "DLKcat", "finetuned"), "other");
  assert.equal(taskKey("function", "toString", "trained"), "other");
  assert.equal(taskKey("function", "__proto__", "trained"), "other");
  assert.equal(taskKey("function", "DeepLocMulti · Example"), "localization");
  assert.equal(taskKey("function", "EpHod · Example"), "enzymes");
  const m = entry("a", { category: "function", name: "DLKcat · Small" });
  assert.match(taskPurpose(m, true), /周转数/);
  assert.match(taskPurpose(m, false), /turnover/);
  for (const fields of [{ visibility: "private" }, { source: "community" }, { model_type: "tool" }, { node_kind: "tool" }]) {
    assert.equal(taskPurpose({ ...m, ...fields }, false), undefined);
  }
});

test("the purpose search is bilingual and still recognizes individual variant names", () => {
  const row = { task: "enzymes", category: "function", kind: "finetuned", name: "DLKcat · Small", enabled: true };
  for (const term of ["DLKcat", "enzyme", "酶学性质", "周转数", " small   DLKCAT "]) {
    assert.equal(modelPage([row], term, "protein", 0).visible[0], row);
  }
  assert.equal(modelPage([row], "", "foundation", 0).total, 0);
  assert.equal(modelPage([row], "", "enabled", 0).total, 1);
});

test("specific endpoints distinguish families within one task in either language", () => {
  const samples = ["DLKcat", "DeepET_Topt", "EpHod"].map(name => ({
    task: "enzymes", name, category: "function", kind: "finetuned", enabled: true,
  }));
  for (const [term, index] of [["kcat", 0], ["周转数", 0], ["optimum temperature", 1], ["最适温度", 1],
    ["optimum pH", 2], ["最适 pH", 2]]) {
    assert.deepEqual(modelPage(samples, term, "all", 0).visible, [samples[index]]);
  }
  assert.equal(modelPage(samples, "酶学性质", "protein", 0).total, samples.length);
  const backbone = entry("f", { category: "function", name: "DLKcat", model_type: "foundation" });
  assert.equal(taskPurpose(backbone, false), tasks.foundation.purpose[0]);
});

test("plaza links preserve type and display name and never open a run or a private workspace", () => {
  for (const row of [...rows, { kind: "trained", name: "A&B + X/#? 预测" }]) {
    const url = new URL(plazaLink(row), "https://example.invalid");
    assert.equal(url.pathname, "/models");
    assert.deepEqual(Object.fromEntries(url.searchParams), { source: "platform", kind: row.kind, q: row.name });
    assert.equal(url.hash, "");
  }
});
