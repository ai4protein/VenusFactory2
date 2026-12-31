/** Index published, immutable profile panels. No arbitrary sequence inputs. */
import source from "./registry.json" with { type: "json" };
import { catalogQuery } from "../lib/catalogSearch";
import { releases } from "./releases";
import { profileTopics, topicOf } from "./topics";
export { topicOf } from "./topics";
import labels from "./names.zh.json" with { type: "json" };

export const registry = source;
export type Profile = (typeof registry.profiles)[number];
export type Example = (typeof registry.examples)[number];
// An accession occurs in exactly one release. A human record can occur
// in multiple panels, at different offsets, with the same UniProt identity.
export type Registry = typeof registry;
type Panel = { key: string; registry: Registry; asset: URL; references: ReadonlyMap<string, Example> };
export const panels: Panel[] = releases.map(({ key, registry, asset }) => ({
  key, registry, asset, references: new Map(registry.examples.map(row => [row.id, row] as const)),
}));
const index = new Map<string, Panel>();
export const profiles = new Map<string, Profile>();
export const examples = new Map<string, Example>();
for (const panel of panels) {
  for (const model of panel.registry.profiles) {
    if (index.has(model.id)) throw Error("Duplicate Pfam accession");
    index.set(model.id, panel);
    profiles.set(model.id, model);
  }
  for (const entry of panel.registry.examples) {
    const other = examples.get(entry.id);
    if (other && (other.gene !== entry.gene || other.recordSha256 !== entry.recordSha256))
      throw Error("Inconsistent UniProt identity");
    examples.set(entry.id, entry);
  }
}

export function panelFor(id: string): Panel {
  const panel = index.get(id);
  if (!panel) throw Error("Inconsistent structural profile library");
  return panel;
}

export const profileTypes: Record<string, [string, string]> = {
  domain: ["Domain", "结构域"],
  family: ["Family", "家族"],
  repeat: ["Repeat", "重复单元"],
  coiled_coil: ["Coiled coil", "卷曲螺旋"],
  conserved_site: ["Conserved site", "保守位点"],
};

export const typeLabel = (kind: string, zh: boolean) => profileTypes[kind]?.[zh ? 1 : 0] ?? kind;

function clean(value: string): string {
  return value.normalize("NFKC").toLowerCase().replace(/[-_\s]+/gu, " ").trim();
}

function exactTerms(row: Profile) {
  return [row.id, row.version, row.name, row.interpro, row.article];
}

const chinese: Record<string, string> = labels;
export function profileTitle(model: Profile, zh: boolean) {
  return zh ? (chinese[model.id] || model.label) : model.label;
}

/** Retain the accession when a search identifies one reference unambiguously. */
export function initialReference(model: Profile, query: string): string {
  const term = clean(catalogQuery(query));
  const refs = model.references;
  const id = refs.find(k => clean(k) === term);
  if (id) return id;
  const gene = refs.filter(k => clean(examples.get(k)!.gene) === term);
  return gene.length === 1 ? gene[0] : refs[0];
}

/** UniProt sometimes appends a nested breakdown of mature products. */
export function referenceName(entry: Example) {
  return entry.label.split(" [Cleaved into:", 1)[0];
}

export function listPosition(key: string, index: number, size: number) {
  if (size <= 0 || index < 0 || index >= size) return;
  if (key === "Home") return 0;
  if (key === "End") return size - 1;
  if (key === "ArrowDown") return Math.min(index + 1, size - 1);
  if (key === "ArrowUp") return Math.max(index - 1, 0);
}

const prepared = Array.from(profiles.values(), model => {
  const topic = topicOf(model);
  const terms = exactTerms(model).map(clean);
  const proteins = model.references.map(k => examples.get(k)!).flatMap(x => [x.gene, x.id, referenceName(x)]);
  const target = clean([...terms, model.label, chinese[model.id], ...proteins, ...profileTypes[model.kind], ...profileTopics[topic],
    "Pfam", "HMM", "隐马尔可夫模型"].join(" "));
  return { model, terms, target, topic };
});

export function matchProfiles(query: string, kind = "", topic = ""): Profile[] {
  const raw = catalogQuery(query).normalize("NFKC").trim();
  const term = clean(raw);
  // Reserved names and separator-only searches must not fall through to
  // "proto" (which can match proton transport) or an unfiltered list.
  if (raw && (!term || /^__.*__$/.test(raw))) return [];
  const words = term.split(" ");
  const accession = /^(?:pf\d{5}(?:\.\d+)?|ipr\d{6})$/.test(term);
  const found = prepared.filter(x => (!kind || x.model.kind === kind) && (!topic || x.topic === topic)
    && (accession ? x.terms.includes(term) : words.every(w => x.target.includes(w))));
  const order = (x: (typeof prepared)[number]) => {
    if (!term) return 0;
    if (x.terms.includes(term)) return 0;
    return x.terms.some(t => t.startsWith(term)) ? 1 : 2;
  };
  return found.sort((a, b) => order(a) - order(b)).map(x => x.model);
}

/** A link can specify a profile or an accession. Unknown IDs must never select a lookalike. */
export function profileLink(query: string, selected?: string, ref?: string) {
  const p = new URLSearchParams();
  if (query) p.set("q", catalogQuery(query));
  if (selected) p.set("profile", selected);
  if (ref) p.set("entry", ref);
  return "/models/profiles" + (p.size ? "?" + p : "");
}

export function scoreSummary(values: number[], selected: number, panelSize = registry.examples.length) {
  if (!Array.isArray(values) || values.length !== panelSize || !Number.isInteger(selected)
    || selected < 0 || selected >= values.length) throw Error("Invalid results");
  for (const value of values) if (!Number.isFinite(value)) throw Error("Invalid score");
  const score = values[selected];
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  const median = sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  const min = sorted[0], max = sorted[sorted.length - 1];
  const bins = Array<number>(24).fill(0);
  const bin = (x: number) => Math.max(0, Math.min(bins.length - 1,
    Math.floor((x - min) / (max - min || 1) * bins.length)));
  for (const x of sorted) bins[bin(x)] += 1;
  const rank = 1 + values.filter(x => x > score).length;
  const ties = values.filter(x => x === score).length;
  return { score, min, median, max, bins, active: bin(score), rank, ties };
}

export function scoreFile(profile: Profile, scores: number[]): string {
  const { registry } = panelFor(profile.id);
  scoreSummary(scores, 0, registry.examples.length);
  const lines = [["profile", "uniprot", "gene", "score_bits", "pfam_cross_reference", "panel_sha256"]];
  registry.examples.forEach((x, i) => {
    if (!/^[A-Za-z0-9][A-Za-z0-9_.-]*$/.test(x.gene)) throw Error("Unsafe reference label");
    lines.push([profile.version, x.id, x.gene, scores[i].toFixed(6),
      profile.references.includes(x.id) ? "present" : "not_listed", registry.sha256]);
  });
  return lines.map(row => row.join(",")).join("\r\n") + "\r\n";
}
