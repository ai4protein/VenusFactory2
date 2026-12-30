import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { readPublicCatalog, variantCount } from "../src/lib/platformCoverage.ts";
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
      assert.deepEqual(Object.keys(m).sort(), ["enabled", "name"]);
      assert.equal(typeof m.enabled, "boolean");
      assert.ok(m.name.trim() && m.name.length <= 200);
      if (kind === "foundation") assert.equal(m.enabled, false);
    }
  }
});

test("all variants are reachable once in every relevant filter without overwriting similar names", () => {
  for (const group of ["all", "enabled", ...kinds]) {
    const expected = rows.filter(row => group === "all" || (group === "enabled" ? row.enabled : row.kind === group));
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
  assert.deepEqual(result.models.pretrained, [{ name: "Index", enabled: true }]);
  assert.deepEqual(result.counts, { foundation: 1, pretrained: 1, finetuned: 1, trained: 1, enabled: 1, tools: 2 });
  assert.equal(orderVariants(result.models).filter(row => row.enabled).length, 1);
  assert.doesNotMatch(JSON.stringify(result), /private notes|author_email|@|"id"|"description"/);
});

test("a private, malformed or missing second batch invalidates the entire projection", async () => {
  const batch = Array.from({ length: 100 }, (_, i) => entry(String(i)));
  for (const last of [[entry("100", { visibility: "private" })], [entry("100", { source: "community" })],
    [entry("100", { available: "yes" })], [entry("0")], [entry("100", { name: " " })], []]) {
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
    { name: "Atlas · Small", kind: "finetuned", enabled: true },
    { name: "Atlas · Medium", kind: "finetuned", enabled: false },
  ];
  const other = modelPage(synthetic, "mEdIUm    atlas", "enabled", 10);
  assert.equal(other.total, 0);
  assert.equal(other.counts.all, 1);
  assert.equal(other.counts.finetuned, 1);
  assert.equal(other.index, 0);
  assert.deepEqual(modelPage([], "", "all", 0).visible, []);
});

test("plaza links preserve type and display name and never open a run or a private workspace", () => {
  for (const row of [...rows, { kind: "trained", name: "A&B + X/#? 预测" }]) {
    const url = new URL(plazaLink(row), "https://example.invalid");
    assert.equal(url.pathname, "/models");
    assert.deepEqual(Object.fromEntries(url.searchParams), { source: "platform", kind: row.kind, q: row.name });
    assert.equal(url.hash, "");
  }
});
