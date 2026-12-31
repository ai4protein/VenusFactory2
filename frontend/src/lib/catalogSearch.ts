import type { Catalog } from "./modelPlatform";
import type { PlazaGroup } from "./plazaGroups";
import { inferenceEnabled, isUtility, publicKind, validCategories } from "./platformCoverage";

// Match the browser's maxlength even for a pasted link. Never send half
// of a UTF-16 surrogate pair as a different character to the server.
export function catalogQuery(raw: string) {
  return raw.slice(0, 200).replace(/[\uD800-\uDBFF]$/, "");
}

export function resultCount(total: number | undefined, kind: string, zh: boolean): string {
  const value = total ?? "–";
  if (kind === "tool") return zh ? value + " 个工具" : value + (total === 1 ? " tool" : " tools");
  if (kind) return zh ? value + " 个模型版本" : value + (total === 1 ? " model variant" : " model variants");
  if (total === 1) return zh ? "1 条结果" : "1 result";
  return zh ? value + " 个模型与工具" : value + " models & tools";
}

// Several backbones for the same task share one result. Only describe
// the grouping if every server entry in the current filter is present.
function groupedCount(total: number | undefined, kind: string, zh: boolean, groups?: readonly PlazaGroup[]) {
  const fallback = resultCount(total, kind, zh);
  if (!total || !groups?.length) return fallback;
  let tools = 0, models = 0;
  for (const { variants } of groups) {
    for (const entry of variants) {
      if (isUtility(entry)) tools++;
      else models++;
    }
  }
  if (models + tools !== total) return fallback;
  const parts = [];
  if (models) parts.push(resultCount(models, "model", zh));
  if (tools) parts.push(resultCount(tools, "tool", zh));
  const entries = parts.join(zh ? "、" : ", ");
  if (groups.length === total) return entries;
  const label = groups.length + (zh ? " 组" : groups.length === 1 ? " group" : " groups");
  return label + (zh ? "（" + entries + "）" : " (" + entries + ")");
}

// Browser matches never change the server count, filters or page offsets.
export function plazaCount(total: number | undefined, kind: string, zh: boolean, hits?: number, groups?: readonly PlazaGroup[]) {
  const server = groupedCount(total, kind, zh, groups);
  if (!hits) return server;
  const browser = zh ? hits + " 个 Pfam 模型" : hits + (hits === 1 ? " Pfam profile" : " Pfam profiles");
  if (!total) return browser;
  return zh ? "服务端 " + server + " · " + browser : server + " on server · " + browser;
}

export function incompleteCatalog(catalog: Catalog) {
  return Boolean(catalog.unavailable_sources?.length || catalog.unavailable_tools?.length);
}

export function checkedCatalog(result: Catalog) {
  if (!result || !Array.isArray(result.items) || !Number.isSafeInteger(result.total)
      || result.total < result.items.length || !validCategories(result.categories)
      || !Array.isArray(result.unavailable_sources)
      || (result.unavailable_tools !== undefined && !Array.isArray(result.unavailable_tools))
      || result.items.some(m => !m || typeof m.id !== "string" || !m.id || typeof m.name !== "string" || !m.name || typeof m.category !== "string" || !m.category)) {
    throw new Error("Invalid catalog response");
  }
  const seen = new Set<string>();
  for (const card of result.items) {
    if (!card.id.trim() || !card.name.trim() || !card.category.trim() || seen.has(card.id)) {
      throw new Error("Incomplete or duplicate catalog entry");
    }
    seen.add(card.id);
    if (card.source === "platform") publicKind(card);
  }
  return result;
}

// The older catalog groups six analysis utilities under node_kind=model.
// Collect explicit catalog views before grouping, so later batches and
// different backbones for the same task remain reachable on the same page.
export async function modelView(
  read: (offset: number) => Promise<Catalog>,
  category: string,
  enabled: boolean,
  selection: { platform: boolean; kind: string } = { platform: false, kind: "model" },
): Promise<Catalog> {
  const first = checkedCatalog(await read(0));
  const ids = new Set<string>();
  const unavailable = new Set<string>();
  const missingTools = new Set<string>();
  const categories: Record<string, number> = Object.create(null);
  const items: Catalog["items"] = [];
  let page = first;
  for (;;) {
    if (page.total !== first.total || page.total > 10000 || page.items.length !== Math.min(100, page.total - ids.size)) {
      throw new Error("Incomplete catalog");
    }
    for (const key of page.unavailable_sources) unavailable.add(key);
    for (const key of page.unavailable_tools || []) missingTools.add(key);
    for (const card of page.items) {
      if (ids.has(card.id)) throw new Error("Catalog changed while loading");
      ids.add(card.id);
      if (selection.platform && card.source !== "platform") throw new Error("Unexpected catalog source");
      if (selection.kind === "model" || selection.kind === "inference") {
        if (isUtility(card)) continue;
      } else if (selection.kind === "tool" ? !isUtility(card) : selection.kind && selection.kind !== card.model_type) {
        throw new Error("Unexpected catalog type");
      }
      if (enabled && !inferenceEnabled(card)) continue;
      categories[card.category] = (categories[card.category] || 0) + 1;
      if (!category || category === card.category) items.push(card);
    }
    if (ids.size === first.total) break;
    page = checkedCatalog(await read(ids.size));
  }
  return { ...first, items, total: items.length, categories,
    unavailable_sources: [...unavailable], unavailable_tools: [...missingTools] };
}
