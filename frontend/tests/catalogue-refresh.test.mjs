import assert from "node:assert/strict";
import { test } from "node:test";
import { readFileSync } from "node:fs";
import { fetchSnapshot } from "../scripts/catalogue-snapshot.mjs";
import { catalogDifferences } from "../scripts/sync-readme.mjs";

const record = id => ({
  source: "platform", visibility: "public", node_kind: "model", model_type: "pretrained",
  name: "Method " + id, id: "entry-" + id, category: "example", available: true, predictable: id > 0,
});
const page = (items, total = items.length) => ({
  categories: { example: total }, unavailable_sources: [], items, total,
});

test("a catalog check verifies each page and keeps an anonymous cookie only for that read", async () => {
  const items = Array.from({ length: 101 }, (_, index) => record(index));
  const anonymous = "visitor=" + "b".repeat(64);
  const calls = [];
  const get = async (url, options) => {
    assert.equal(options.redirect, "error");
    assert.equal(options.headers.Authorization, undefined);
    assert.equal(options.headers.Cookie, calls.length % 2 === 0 ? undefined : anonymous);
    const offset = calls.length % 2 === 0 ? 0 : 100;
    assert.equal(url, "https://venusfactory.bio/api/model-platform/catalog?source=platform&mine=false&limit=100&offset=" + offset);
    calls.push(url);
    return Response.json(page(items.slice(offset, offset + 100), items.length),
      { headers: { "set-cookie": anonymous + "; Secure; HttpOnly" } });
  };
  for (let i = 0; i < 2; i++) {
    const snapshot = await fetchSnapshot(get);
    assert.equal(snapshot.counts.enabled, 100);
    assert.equal(snapshot.models.pretrained.length, 101);
    assert.deepEqual(Object.keys(snapshot.models.pretrained[0]).sort(), ["category", "enabled", "name"]);
    assert.ok(!JSON.stringify(snapshot).includes(anonymous));
  }
  assert.equal(calls.length, 4);
});

test("reordering and the capture date do not hide changes at equal counts", async () => {
  const items = [record(0), record(1), { ...record(1), id: "entry-2" }, record(3)];
  const before = await fetchSnapshot(async () => Response.json(page(items)));
  const later = structuredClone(before);
  later.date = "2000-01-01";
  later.models.pretrained.reverse();
  assert.deepEqual(catalogDifferences(before, later), []);
  for (const change of [
    rows => { rows[0].category = "other"; },
    rows => { rows[0].name = "Replacement"; },
    rows => { rows[0].enabled = false; rows[3].enabled = true; },
    rows => { rows[1] = rows[0]; }, // Same set of labels, different multiplicities.
  ]) {
    const modified = structuredClone(later);
    change(modified.models.pretrained);
    const differences = catalogDifferences(before, modified);
    assert.equal(differences.length, 1);
    assert.match(differences[0], /^pretrained model/);
    assert.doesNotMatch(differences[0], /Method|Replacement/);
  }
  later.counts.tools++;
  assert.deepEqual(catalogDifferences(before, later), ["tools count 0 → 1"]);
});

test("an unavailable, incomplete or non-public listing cannot confirm the snapshot", async () => {
  await assert.rejects(fetchSnapshot(async () => new Response(null, { status: 503 })), /failed \(503\)/);
  const get = data => async () => Response.json(data);
  await assert.rejects(fetchSnapshot(get(page([], 1))), /Incomplete catalog/);
  await assert.rejects(fetchSnapshot(get(page([record(2), record(2)]))), /Unverified catalog/);
  await assert.rejects(fetchSnapshot(get(page([{ ...record(1), visibility: "private" }]))), /Non-public/);
  await assert.rejects(fetchSnapshot(get(page([{ ...record(1), predictable: null }]))), /Unknown catalog status/);
});

test("both catalog tables lead to the same read-only verification instructions", () => {
  const read = name => readFileSync(new URL("../../" + name, import.meta.url), "utf8");
  const guide = read("docs/development.md");
  const heading = "Keep the repository front page current";
  assert.ok(guide.includes("## " + heading));
  const part = guide.split("## " + heading)[1].split(/\r?\n## /)[0];
  assert.ok(part.includes("node frontend/scripts/sync-readme.mjs --check-live"));
  const route = "](docs/development.md#" + heading.toLowerCase().replaceAll(" ", "-") + ")";
  for (const file of ["README.md", "README_CN.md"]) {
    const afterTable = read(file).split("<!-- catalog:end -->")[1];
    assert.ok(afterTable.split(/\r?\n## /)[0].includes(route), file);
  }
});
