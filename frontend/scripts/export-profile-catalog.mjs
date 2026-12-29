/** Emit a portable, read-only directory with paper attribution and browser links. */
import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import registry from "../src/profiles/registry.json" with { type: "json" };
import names from "../src/profiles/names.zh.json" with { type: "json" };
import papers from "../src/profiles/papers.json" with { type: "json" };

function cell(value) {
  assert(value !== undefined && value !== null);
  const text = String(value);
  assert(text && !/^\s*[=+@-]|[\r\n\t]/.test(text), "Unsafe or empty cell");
  return /[",]/.test(text) ? '"' + text.replaceAll('"', '""') + '"' : text;
}

const rows = [[
  "pfam_version", "name", "label_en", "label_zh", "entry_type", "interpro",
  "match_states", "seed_sequences", "reference_count", "listed_cross_references",
  "related_paper_pmid", "journal", "year", "related_paper_citations_europe_pmc",
  "citations_as_of", "paper_also_listed_by_pfam", "paper_url", "pfam_url", "interpro_url",
  "open_en", "open_zh", "source_sha256", "parameter_sha256", "bundle_sha256",
]];
for (const model of registry.profiles) {
  const paper = papers[model.article];
  const path = "/models/profiles?profile=" + model.id;
  rows.push([
    model.version, model.name, model.label, names[model.id], model.kind, model.interpro,
    model.width, model.alignmentSize, registry.examples.length, model.references.length,
    model.article, paper.journal, model.year, model.citations, registry.asOf, paper.pfamListed,
    "https://europepmc.org/article/MED/" + model.article,
    "https://www.ebi.ac.uk/interpro/entry/pfam/" + model.id + "/",
    "https://www.ebi.ac.uk/interpro/entry/InterPro/" + model.interpro + "/",
    "https://venusfactory.bio/en" + path, "https://venusfactory.bio/zh" + path,
    model.weightSha256, model.parameterSha256, registry.sha256,
  ]);
}
assert.equal(rows.length, 101);
assert(rows.every(row => row.length === rows[0].length));
const csv = "\ufeff" + rows.map(row => row.map(cell).join(",")).join("\r\n") + "\r\n";
if (process.argv.length === 2) process.stdout.write(csv);
else {
  assert(process.argv.length === 3 && process.argv[2].endsWith(".csv"));
  writeFileSync(process.argv[2], csv, { flag: "wx" });
}
