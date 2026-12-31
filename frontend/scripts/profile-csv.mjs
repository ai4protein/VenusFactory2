/** The first 24 columns follow the original 100-profile export. */
import assert from "node:assert/strict";
import { topicLabel, topicOf } from "../src/profiles/topics.ts";

export function csvCell(value) {
  assert(value !== undefined && value !== null);
  const text = String(value);
  assert(text && !/^\s*[=+@-]|[\u0000-\u001f\u007f]/.test(text), "Unsafe or empty cell");
  return /[",]/.test(text) ? '"' + text.replaceAll('"', '""') + '"' : text;
}

export function profileCsv(releases, names, papers) {
  const rows = [[
    "pfam_version", "name", "label_en", "label_zh", "entry_type", "interpro",
    "match_states", "seed_sequences", "reference_count", "listed_cross_references",
    "related_paper_pmid", "journal", "year", "related_paper_citations_europe_pmc",
    "citations_as_of", "paper_also_listed_by_pfam", "paper_url", "pfam_url", "interpro_url",
    "open_en", "open_zh", "source_sha256", "parameter_sha256", "bundle_sha256",
    "topic_en", "topic_zh", "reference_panel",
  ]];
  const seen = new Set();
  for (const { key, registry } of releases) {
    for (const model of registry.profiles) {
      assert.match(model.id, /^PF\d{5}$/);
      assert(Object.hasOwn(names, model.id) && !seen.has(model.id));
      seen.add(model.id);
      const paper = papers[model.article];
      const path = "/models/profiles?profile=" + model.id;
      const topic = topicOf(model);
      rows.push([
        model.version, model.name, model.label, names[model.id], model.kind, model.interpro,
        model.width, model.alignmentSize, registry.examples.length, model.references.length,
        model.article, paper.journal, model.year, model.citations, registry.asOf, paper.pfamListed,
        "https://europepmc.org/article/MED/" + model.article,
        "https://www.ebi.ac.uk/interpro/entry/pfam/" + model.id + "/",
        "https://www.ebi.ac.uk/interpro/entry/InterPro/" + model.interpro + "/",
        "https://venusfactory.bio/en" + path, "https://venusfactory.bio/zh" + path,
        model.weightSha256, model.parameterSha256, registry.sha256,
        topicLabel(topic, false), topicLabel(topic, true), key,
      ]);
    }
  }
  assert.equal(seen.size, Object.keys(names).length);
  assert(rows.every(row => row.length === rows[0].length));
  return "\ufeff" + rows.map(row => row.map(csvCell).join(",")).join("\n") + "\n";
}
