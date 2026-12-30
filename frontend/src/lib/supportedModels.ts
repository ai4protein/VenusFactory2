import type { ModelKind, PublicModels } from "./platformCoverage";

export const kinds = ["pretrained", "finetuned", "foundation", "trained"] as const;
export type ModelFilter = "all" | "enabled" | ModelKind;
export type ModelBrowse = { group: ModelFilter; query: string; page: number };
export type Variant = { name: string; kind: ModelKind; enabled: boolean };
export const pageSize = 8;

// Vary the initial examples without merging variants. The display prefix only
// affects order. Neither identity nor eligibility is inferred from the name.
export function orderVariants(models: PublicModels): Variant[] {
  const queue = kinds.map(kind => models[kind].map(row => ({ ...row, kind })));
  const rows: Variant[] = [];
  const prefixes = new Set<string>();
  const rest: Variant[] = [];
  const longest = Math.max(...queue.map(items => items.length));
  for (let i = 0; i < longest; i++) {
    for (const items of queue) {
      const row = items[i];
      if (!row) continue;
      const prefix = row.name.split(/[ ._·-]/, 1)[0].toLowerCase();
      if (prefixes.has(prefix)) rest.push(row);
      else rows.push(row);
      prefixes.add(prefix);
    }
  }
  return rows.concat(rest);
}

export function modelPage(rows: Variant[], query: string, group: ModelFilter, page: number) {
  const words = query.toLowerCase().trim().split(/\s+/).filter(Boolean);
  const matches = rows.filter(item => words.every(w => item.name.toLowerCase().includes(w)));
  const counts: Record<ModelFilter, number> = {
    all: matches.length, enabled: 0, pretrained: 0, finetuned: 0, foundation: 0, trained: 0,
  };
  for (const row of matches) {
    counts[row.kind]++;
    if (row.enabled) counts.enabled++;
  }
  const filtered = matches.filter(row => group === "all" || (group === "enabled" ? row.enabled : row.kind === group));
  const total = filtered.length;
  const pages = Math.ceil(total / pageSize);
  const index = Math.max(0, Math.min(page, pages - 1));
  const start = index * pageSize;
  return { counts, total, pages, index, start, visible: filtered.slice(start, start + pageSize) };
}

export function plazaLink(item: Variant) {
  const params = new URLSearchParams({ source: "platform", kind: item.kind, q: item.name });
  return "/models?" + params;
}
