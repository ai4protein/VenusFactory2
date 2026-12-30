import type { ModelKind, PublicModels } from "./platformCoverage";
import { type Domain, type TaskKey, taskKey, taskOrder, tasks, variantPurpose } from "./modelTasks.ts";

export const kinds = ["pretrained", "finetuned", "foundation", "trained"] as const;
export type ModelFilter = "all" | "enabled" | Domain;
export type ModelBrowse = { group: ModelFilter; query: string; page: number };
export type Variant = { name: string; kind: ModelKind; category: string; enabled: boolean; task: TaskKey };
export const pageSize = 8;

export function orderVariants(models: PublicModels): Variant[] {
  const rows = kinds.flatMap(kind => models[kind].map(row => ({
    ...row, kind, task: taskKey(row.category, row.name, kind),
  })));
  return rows.sort((a, b) => taskOrder.indexOf(a.task) - taskOrder.indexOf(b.task));
}

export function modelPage(rows: Variant[], query: string, group: ModelFilter, page: number) {
  const words = query.toLowerCase().trim().split(/\s+/).filter(Boolean);
  const matches = rows.filter(row => {
    const task = tasks[row.task];
    const text = [row.name, ...task.label, ...variantPurpose(row.task, row.name)].join(" ").toLowerCase();
    return words.every(w => text.includes(w));
  });
  const counts: Record<ModelFilter, number> = {
    all: matches.length, enabled: 0, protein: 0, sequence: 0, molecule: 0, foundation: 0, other: 0,
  };
  for (const row of matches) {
    counts[tasks[row.task].domain]++;
    if (row.enabled) counts.enabled++;
  }
  const filtered = matches.filter(row => group === "all" || (group === "enabled" ? row.enabled : tasks[row.task].domain === group));
  const buckets = new Map<TaskKey, Variant[]>();
  for (const row of filtered) {
    const bucket = buckets.get(row.task);
    if (bucket) bucket.push(row);
    else buckets.set(row.task, [row]);
  }
  const total = filtered.length;
  const pages = Math.ceil(total / pageSize);
  const index = Math.max(0, Math.min(page, pages - 1));
  const start = index * pageSize;
  return { buckets, counts, total, pages, index, start, visible: filtered.slice(start, start + pageSize) };
}

export function plazaLink(item: Variant) {
  const params = new URLSearchParams({ source: "platform", kind: item.kind, q: item.name });
  return "/models?" + params;
}
