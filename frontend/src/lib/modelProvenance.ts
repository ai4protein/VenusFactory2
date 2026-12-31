import type { ModelCard } from "./modelPlatform";

/** The published DLKcat model and Factory runs on the dataset have distinct identities. */
export function isFactoryKcat(card: ModelCard) {
  return card.source === "platform" && card.visibility === "public" && card.category === "function" &&
    card.adapter === "function" && card.model_type === "finetuned" && card.training_dataset === "DLKcat" &&
    card.provenance === "factory_reference_training" && card.name.startsWith("DLKcat · ");
}

/** Keep the typed query in the URL and never map a private model name. */
export function publicCatalogTerm(term: string, privateOnly: boolean) {
  const raw = term.trim();
  if (privateOnly) return raw;
  const key = raw.normalize("NFKC").toLowerCase().replace(/[-_\s·]/gu, "");
  if (key === "dlkcat") return "DLKcat";
  if (["kcat", "turnovernumber", "enzymeturnover", "enzymeturnovernumber", "周转数", "酶周转数", "催化常数"].includes(key)) return "Kcat";
  return raw;
}
