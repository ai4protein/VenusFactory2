import assert from "node:assert/strict";
import { test } from "node:test";
import { readFileSync } from "node:fs";
import { groupModels } from "../src/lib/plazaGroups.ts";
import { catalogQuery, checkedCatalog, incompleteCatalog, modelView } from "../src/lib/catalogSearch.ts";
import { markFailedRoute, needsPageLoad } from "../src/lib/routeRecovery.ts";
import { readCoverage, variantCount } from "../src/lib/platformCoverage.ts";
import { resources, sourceGroups, inGroup } from "../src/lib/sourceDirectory.ts";

function entry(i, fields = {}) {
  return {
    id: String(i), source: "platform", visibility: "public", name: "Index " + i,
    category: "search", node_kind: "model", model_type: "pretrained",
    available: true, predictable: true, ...fields,
  };
}
function page(items, other = {}) {
  return { total: items.length, categories: {}, unavailable_sources: [], items, ...other };
}

test("count catalog IDs once, separate gateways and utilities, require both inference flags", async () => {
  const cards = [
    entry(1), entry(2, { model_type: "foundation" }), entry(3, { model_type: "tool" }),
    entry(4, { node_kind: "tool", model_type: undefined }),
    entry(5, { available: false }), entry(6, { predictable: false, model_type: "finetuned" }),
    entry(7, { model_type: "trained" }),
  ];
  const counts = await readCoverage(async () => page(cards));
  assert.deepEqual(counts, { foundation: 1, pretrained: 2, trained: 1, finetuned: 1, enabled: 2, tools: 2 });
  assert.equal(variantCount(counts), 5);
  const list = await modelView(async () => page(cards), "", false);
  assert.equal(list.total, variantCount(counts));
  const enabled = await modelView(async () => page(cards), "", true);
  assert.deepEqual(enabled.items.map(row => row.id), ["1", "7"]);
});

test("all catalog offsets are platform only, bounded, stable and complete", async () => {
  const all = Array.from({ length: 201 }, (_, i) => entry(i));
  const offsets = [];
  const data = await readCoverage(async path => {
    const url = new URL(path, "https://example.invalid");
    const offset = Number(url.searchParams.get("offset"));
    assert.equal(url.pathname, "/catalog");
    assert.equal(url.searchParams.get("mine"), "false");
    assert.equal(url.searchParams.get("source"), "platform");
    assert.equal(url.searchParams.get("limit"), "100");
    offsets.push(offset);
    return page(all.slice(offset, offset + 100), { total: all.length });
  });
  assert.deepEqual(offsets, [0, 100, 200]);
  assert.equal(data.enabled, 201);
  const none = await readCoverage(async () => page([]));
  assert.equal(variantCount(none), 0);
});

const badCatalogs = {
  "private entry": page([entry(1, { visibility: "private" })]),
  "non-platform source": page([entry(1, { source: "community" })]),
  "ambiguous online state": page([entry(1, { available: undefined })]),
  "unknown model type": page([entry(1, { model_type: "other" })]),
  "missing stable ID": page([entry("")]),
  "duplicate entry": page([entry(1), entry(1)]),
  "missing page": page([], { total: 1 }),
  "unavailable entry provider": page([], { unavailable_sources: ["timeout"] }),
  "unavailable tool provider": page([], { unavailable_tools: ["missing"] }),
  "invalid total": page([], { total: -1 }),
  "malformed status": page([], { unavailable_sources: false }),
  "unbounded scan": page([], { total: 10001 }),
};
for (const [reason, body] of Object.entries(badCatalogs)) {
  test("never publish a partial count for " + reason, async () => {
    await assert.rejects(readCoverage(async () => body));
  });
}

test("reject mid-scan changes rather than presenting mixed snapshots", async () => {
  const cards = Array.from({ length: 100 }, (_, i) => entry(i));
  for (const last of [page([entry(100)], { total: 102 }), page([entry(44)], { total: 101 })]) {
    const first = page(cards, { total: 101 });
    await assert.rejects(readCoverage(async path => path.endsWith("offset=0") ? first : last));
    await assert.rejects(modelView(async offset => offset === 0 ? first : last, "", true));
  }
});

test("all model pages contribute to facets, and late provider errors remain visible", async () => {
  const cards = Array.from({ length: 100 }, (_, i) => entry(i));
  const result = await modelView(async offset => offset === 0 ? page(cards, { total: 101 })
    : page([entry("late", { category: "processing" })], { total: 101, unavailable_tools: ["service"] }), "processing", true);
  assert.equal(result.total, 1);
  assert.equal(result.items[0].id, "late");
  assert.equal(result.categories.search, 100);
  assert.equal(result.categories.processing, 1);
  assert.ok(incompleteCatalog(result));
  assert.equal(incompleteCatalog(page([])), false);
  for (const invalid of [{}, null, page([null]), page([entry(1)], { total: 0 }), page([], { items: null })]) {
    assert.throws(() => checkedCatalog(invalid));
  }
});

test("an overlong shared search term never splits a Unicode character", () => {
  assert.equal(catalogQuery("a".repeat(199) + "📚文"), "a".repeat(199));
  assert.equal(catalogQuery("b".repeat(198) + "📚文"), "b".repeat(198) + "📚");
  assert.equal(catalogQuery("A&B #? 中文"), "A&B #? 中文");
});

test("only explicit revisits to a failed code split get a fresh document", () => {
  const path = "/en/models";
  assert.equal(needsPageLoad(path), false);
  markFailedRoute(path, new Error("Invalid item"));
  assert.equal(needsPageLoad(path), false);
  markFailedRoute(path, new TypeError("Failed to fetch dynamically imported module"));
  assert.equal(needsPageLoad(path + "?q=another"), true);
  assert.equal(needsPageLoad(path + "#catalog"), true);
  assert.equal(needsPageLoad("/en/manual/start"), false);
  assert.equal(needsPageLoad("//example.invalid/en/models"), false);
  assert.equal(needsPageLoad("https://example.invalid/en/models"), false);
});

test("named public filters reject opaque cards and inconsistent scope or item types", async () => {
  const select = (card, kind) => modelView(async () => page([card]), "", false, { platform: true, kind });
  for (const bad of [
    { source: "personal" }, { visibility: "private" }, { node_kind: "unknown" }, { model_type: "" },
    { predictable: 1 }, { available: "true" }, { category: "" },
  ]) await assert.rejects(select(entry(1, bad), "model"));
  await assert.rejects(select(entry(1, { node_kind: "tool", available: undefined }), "tool"));
  await assert.rejects(readCoverage(async () => page([entry(1, { model_type: "tool", predictable: undefined })])));
  for (const kind of ["tool", "foundation", "finetuned"]) await assert.rejects(select(entry(4), kind));
  for (const categories of [null, undefined, [], { custom: -1 }, { custom: 0.5 }, { custom: "5" }, { custom: 1e25 }]) {
    const result = page([entry(1)], { categories });
    assert.throws(() => checkedCatalog(result));
    await assert.rejects(readCoverage(async () => result));
    await assert.rejects(modelView(async () => result, "", false));
  }
  for (const card of [entry(1, { model_type: "tool" }), entry(2, { node_kind: "tool" })]) {
    assert.equal((await select(card, "tool")).total, 1);
  }
  assert.equal((await select(entry(3), "")).total, 1);
});

test("a training dataset can have variants in different server batches", async () => {
  const cards = Array.from({ length: 101 }, (_, i) => entry(i, {
    model_type: "finetuned", adapter: "function", backbone: { name: "shared" }, training_dataset: i % 100 === 0 ? "Journal" : String(i),
    category: i % 100 === 0 ? "function" : "custom",
  }));
  const offsets = [];
  const selected = await modelView(async offset => {
    offsets.push(offset);
    return page(cards.slice(offset, offset + 100), { total: cards.length });
  }, "function", false, { platform: true, kind: "finetuned" });
  assert.deepEqual(offsets, [0, 100]);
  assert.deepEqual(selected.items.map(v => v.id), ["0", "100"]);
  assert.equal(selected.total, 2);
  assert.equal(selected.categories.custom, 99);
  const groups = groupModels(selected.items);
  assert.equal(groups.length, 1);
  assert.equal(groups[0].title, "Journal");
  assert.deepEqual(groups[0].variants.map(v => v.id), ["0", "100"]);
});

test("the overview, mixed catalog and named filters reject the same malformed public tools", async () => {
  for (const bad of [
    { node_kind: undefined }, { node_kind: "other" }, { name: null }, { name: " " },
    { category: "" }, { id: " " }, { available: "false" }, { predictable: 1 },
  ]) {
    const result = page([entry(1, { model_type: "tool", ...bad })]);
    await assert.rejects(readCoverage(async () => result));
    assert.throws(() => checkedCatalog(result));
    for (const platform of [true, false]) {
      await assert.rejects(modelView(async () => result, "", true, { platform, kind: "inference" }));
    }
  }
  assert.throws(() => checkedCatalog(page([entry(1), entry(1)])));
  const privateResult = page([entry(2, { source: "personal", visibility: "private", node_kind: undefined })]);
  assert.equal(checkedCatalog(privateResult), privateResult);
});

// Bind the named resources to existing registrations. These checks concern
// routes and labels only. They do not call or certify an external service.
const tool = path => readFileSync(new URL("../../mcp_tools/tools/" + path, import.meta.url), "utf8");
test("each data or literature source maps to a concrete platform registration", () => {
  const api = tool("database/tools_api.py");
  const search = tool("search/tools_api.py");
  const services = tool("research/services.py");
  const knowledge = tool("research/tools_agent.py").match(/KNOWLEDGE_TOOLS\s*=\s*\[([\s\S]*?)\]/)?.[1];
  const hpa = tool("database/tools_agent.py").match(/DATABASE_TOOLS\s*=\s*\[([\s\S]*?)\]/)?.[1];
  const records = {
    "AlphaFold DB": "alphafold", arXiv: "arxiv", bioRxiv: "biorxiv", BRENDA: "brenda",
    ChEMBL: "chembl", InterPro: "interpro", KEGG: "kegg", NCBI: "ncbi", OpenAlex: "openalex",
    PDB: "rcsb", PubMed: "pubmed", STRING: "string", UniProt: "uniprot",
  };
  for (const tag of Object.values(records)) assert.match(api, new RegExp("@router\\.(?:get|post)\\([\"']/"+tag+"-"));
  const literature = { openFDA: "fda", "Semantic Scholar": "semantic_scholar" };
  for (const tag of Object.values(literature)) assert.ok(search.includes('@router.post("/' + tag + '")'));
  const research = { "Europe PMC": "europepmc", "Open Targets": "opentargets", Ensembl: "ensembl", PubChem: "pubchem" };
  for (const tag of Object.values(research)) assert.ok(knowledge?.includes("query_" + tag + "_tool"));
  assert.match(hpa, /download_hpa_/);
  for (const tag of ["quickgo", "reactome", "pdbe"]) assert.ok(services.includes("('" + tag + "',"));
  const expected = [...Object.keys(records), ...Object.keys(literature), ...Object.keys(research),
    "Human Protein Atlas", "QuickGO", "Reactome"];
  assert.deepEqual(resources.map(item => item.name).sort(), expected.sort());
});

test("the directory is an exhaustive disjoint partition of named sources", () => {
  assert.equal(new Set(resources.map(item => item.url)).size, resources.length);
  assert.ok(resources.every(item => item.en && item.zh && new URL(item.url).protocol === "https:"));
  assert.deepEqual(sourceGroups.flatMap(({ id }) => inGroup(id)), resources);
  assert.equal(inGroup("data").length, 16);
  assert.equal(inGroup("literature").length, 6);
  assert.equal(inGroup("all").length, 22);
});
