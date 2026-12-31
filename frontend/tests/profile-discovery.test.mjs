import assert from "node:assert/strict";
import { test } from "node:test";
import { publicCatalogTerm, isFactoryKcat } from "../src/lib/modelProvenance.ts";
import { profilePage, browseProfiles, PAGE_SIZE } from "../src/profiles/browse.ts";
import { panelFor, profiles, topicOf, matchProfiles } from "../src/profiles/collection.ts";
import { plazaCount } from "../src/lib/catalogSearch.ts";
import { readTopic, profileTopics, topicLabel } from "../src/profiles/topics.ts";

test("complete results distinguish groups, variants and tools without inferring across pages", () => {
  const family = { variants: ["ESM2", "Ankh", "ProtBert", "ProtT5"].map(id => ({ id, node_kind: "model" })) };
  const utility = { variants: [{ id: "utility", node_kind: "tool" }] };
  const legacy = { variants: [{ id: "old-tool", node_kind: "model", model_type: "tool" }] };
  assert.equal(plazaCount(4, "", true, 0, [family]), "1 组（4 个模型版本）");
  assert.equal(plazaCount(4, "", false, undefined, [family]), "1 group (4 model variants)");
  assert.equal(plazaCount(1, "", false, 0, [utility]), "1 tool");
  assert.equal(plazaCount(6, "", false, 0, [family, utility, legacy]), "3 groups (4 model variants, 2 tools)");
  assert.equal(plazaCount(5, "", true, 3, [family, utility]), "服务端 2 组（4 个模型版本、1 个工具） · 3 个 Pfam 模型");
  assert.equal(plazaCount(5, "", false, 1, [family, utility]), "2 groups (4 model variants, 1 tool) on server · 1 Pfam profile");
  assert.equal(plazaCount(9, "", false, 0, [family]), "9 models & tools");
  assert.equal(plazaCount(undefined, "", false, 2, [family]), "2 Pfam profiles");
  assert.equal(plazaCount(0, "", true, 4, []), "4 个 Pfam 模型");
});

test("a browser match never displays as an empty server result", () => {
  assert.equal(plazaCount(0, "", false, 1), "1 Pfam profile");
  assert.equal(plazaCount(undefined, "", true, 3), "3 个 Pfam 模型");
  assert.equal(plazaCount(2, "", false, 5), "2 models & tools on server · 5 Pfam profiles");
  assert.equal(plazaCount(1, "", true, 2), "服务端 1 条结果 · 2 个 Pfam 模型");
  assert.equal(plazaCount(1, "tool", false), "1 tool");
  assert.equal(plazaCount(0, "model", true, 0), "0 个模型版本");
});

test("a training dataset does not identify an original checkpoint", () => {
  const item = { name: "DLKcat · ProtBert", source: "platform", visibility: "public",
    category: "function", adapter: "function", model_type: "finetuned",
    training_dataset: "DLKcat", provenance: "factory_reference_training" };
  assert.equal(isFactoryKcat(item), true);
  for (const change of [{ name: "DLKcat" }, { source: "community" }, { adapter: "personal" },
    { visibility: "private" }, { category: "design" }, { training_dataset: "Other" },
    { provenance: undefined }, { model_type: "foundation" }]) {
    assert.equal(isFactoryKcat({ ...item, ...change }), false);
  }
});

test("kinetics aliases are restricted to complete public queries", () => {
  for (const term of ["Ｋｃａｔ", "酶周转数", "k_cat", "turnover number", "K-cat", "催化常数"]) {
    assert.equal(publicCatalogTerm(term, false), "Kcat");
    assert.equal(publicCatalogTerm(term, true), term);
  }
  assert.equal(publicCatalogTerm(" DL-Kcat ", false), "DLKcat");
  assert.equal(publicCatalogTerm("  DLKcat · ESM2-650M  ", false), "DLKcat · ESM2-650M");
  assert.equal(publicCatalogTerm("  pH ", false), "pH");
});

test("profile pages cover every ID exactly once and preserve deep selections", () => {
  const rows = [...profiles.values()];
  const all = [];
  let id = null;
  for (let i = 0; i < rows.length; i += PAGE_SIZE) {
    const view = profilePage(rows, id);
    assert.equal(view.start, i);
    assert.equal(view.current, rows[i]);
    assert.equal(view.previous, rows[i - PAGE_SIZE]?.id);
    assert.equal(view.next, rows[i + PAGE_SIZE]?.id);
    assert(view.page.length <= PAGE_SIZE);
    all.push(...view.page);
    id = view.next;
  }
  assert.deepEqual(all, rows);
  const last = rows.at(-1);
  assert.equal(profilePage(rows, last.id).current, last);
  assert.equal(profilePage([], null).current, undefined);
  assert.equal(profilePage(rows, "PF99999").current, undefined);
});

test("functional groups partition the catalog and counts respect the other facet", () => {
  const all = browseProfiles("", "", "");
  assert.equal(all.rows.length, profiles.size);
  assert.equal([...all.topics.values()].reduce((a, b) => a + b), profiles.size);
  for (const topic of Object.keys(profileTopics)) {
    assert.equal(readTopic(topic), topic);
    assert.notEqual(topicLabel(topic, false), topicLabel(topic, true));
    const filtered = browseProfiles("", "domain", topic);
    assert.equal(filtered.rows.length, filtered.kinds.get("domain") ?? 0);
    assert.equal(filtered.rows.length, filtered.topics.get(topic) ?? 0);
    assert(filtered.rows.every(m => topicOf(m) === topic && m.kind === "domain"));
    assert.deepEqual(filtered.rows, matchProfiles("", "domain", topic));
  }
  for (const value of ["not-a-topic", "__proto__", "constructor", null]) assert.equal(readTopic(value), "");
  assert.equal(browseProfiles("PF99999", "", "").rows.length, 0);
});

test("exact versions and panel membership fail closed", () => {
  const recent = [...profiles.values()].find(p => /\.\d\d$/.test(p.version));
  assert(recent);
  assert.deepEqual(matchProfiles(recent.version.slice(0, -1)), []);
  assert.throws(() => panelFor("__proto__"), /Inconsistent/);
  for (const model of profiles.values()) {
    const p = panelFor(model.id);
    assert(p.registry.profiles.includes(model));
    assert(model.references.every(k => p.references.has(k)));
  }
});
