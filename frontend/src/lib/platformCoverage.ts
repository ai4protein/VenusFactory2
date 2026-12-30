import type { Catalog, ModelCard } from "./modelPlatform";

type Entry = Pick<ModelCard, "id" | "name" | "category" | "source" | "visibility" | "node_kind" | "model_type" | "available" | "predictable">;
type CatalogPage = Pick<Catalog, "total" | "categories" | "unavailable_sources" | "unavailable_tools"> & { items: Entry[] };

export type Coverage = {
  foundation: number;
  pretrained: number;
  finetuned: number;
  trained: number;
  enabled: number;
  tools: number;
};
export const variantCount = (n: Coverage) => n.foundation + n.pretrained + n.finetuned + n.trained;

export function validCategories(value: unknown) {
  return !!value && typeof value === "object" && !Array.isArray(value)
    && Object.values(value).every(n => Number.isSafeInteger(n) && n >= 0);
}

export function isUtility(entry: Entry) {
  return entry.node_kind === "tool" || entry.model_type === "tool";
}

export function publicKind(entry: Entry): keyof Omit<Coverage, 'enabled'> {
  if (entry.source !== 'platform' || entry.visibility !== 'public') throw new Error('Non-public platform entry');
  if (![entry.id, entry.name, entry.category].every(v => typeof v === "string" && v.trim())
      || (entry.node_kind !== "model" && entry.node_kind !== "tool")) {
    throw new Error("Incomplete public catalog record");
  }
  if (typeof entry.available !== 'boolean' || typeof entry.predictable !== 'boolean') {
    throw new Error('Unknown catalog status');
  }
  if (isUtility(entry)) return 'tools';
  if (!isModelType(entry.model_type)) throw new Error('Unknown model status');
  return entry.model_type;
}

export function inferenceEnabled(entry: Entry) {
  return !isUtility(entry) && entry.model_type !== "foundation"
    && entry.available === true && entry.predictable === true;
}

export type ModelKind = Exclude<keyof Coverage, "enabled" | "tools">;
export type PublicModels = Record<ModelKind, { name: string; category: string; enabled: boolean }[]>;
type Reader = (path: string) => Promise<CatalogPage>;

// Both the dated snapshot and an explicit refresh pass through the same
// checks. Expose only public names, categories and inference flags.
export async function readPublicCatalog(readPage: Reader) {
  const models: PublicModels = { foundation: [], pretrained: [], finetuned: [], trained: [] };
  const counts: Coverage = { foundation: 0, pretrained: 0, finetuned: 0, trained: 0, enabled: 0, tools: 0 };
  const seen = new Set<string>();
  let total: number | undefined;
  do {
    const page = await readPage("/catalog?source=platform&mine=false&limit=100&offset=" + seen.size);
    if (!validCategories(page.categories) || !Number.isSafeInteger(page.total) || page.total < 0 || page.total > 10000
        || (total !== undefined && total !== page.total)
        || !Array.isArray(page.items) || page.items.length !== Math.min(100, page.total - seen.size)
        || !Array.isArray(page.unavailable_sources) || page.unavailable_sources.length
        || (page.unavailable_tools !== undefined && (!Array.isArray(page.unavailable_tools) || page.unavailable_tools.length))) {
      throw new Error("Incomplete catalog");
    }
    total = page.total;
    for (const entry of page.items) {
      const { id } = entry;
      if (typeof id !== "string" || !id || seen.has(id)) {
        throw new Error("Unverified catalog entry");
      }
      seen.add(id);
      const kind = publicKind(entry);
      counts[kind]++;
      if (kind === "tools") continue;
      const enabled = inferenceEnabled(entry);
      if (enabled) counts.enabled++;
      const category = entry.category.trim();
      if (!/^[a-z][a-z0-9_-]{0,63}$/.test(category)) throw new Error("Invalid public category");
      models[kind].push({ name: entry.name.trim(), category, enabled });
    }
  } while (seen.size < total);
  return { counts, models };
}

export async function readCoverage(readPage: Reader): Promise<Coverage> {
  return (await readPublicCatalog(readPage)).counts;
}

export function isModelType(value?: string): value is ModelKind {
  return value === "foundation" || value === "pretrained" || value === "finetuned" || value === "trained";
}
