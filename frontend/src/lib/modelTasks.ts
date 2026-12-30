import type { ModelCard } from "./modelPlatform";
import { isUtility } from "./platformCoverage.ts";

export const domains = {
  protein: ["Protein properties", "蛋白质性质"],
  sequence: ["Sequence & structure", "序列与结构"],
  molecule: ["Small molecules", "小分子"],
  foundation: ["Backbones", "基础模型"],
  other: ["Other models", "其他模型"],
} as const;
export type Domain = keyof typeof domains;
type Task = { domain: Domain; label: [string, string]; purpose: [string, string] };

// These labels are for browsing. Model identity and availability always come
// from the catalog. The same task IDs are used on the home page and in Plaza.
export const tasks = {
  solubility: {
    domain: "protein", label: ["Solubility", "蛋白质溶解度"],
    purpose: ["Estimate whether a protein is soluble.", "预测蛋白质是否可溶。"],
  },
  stability: {
    domain: "protein", label: ["Thermal stability", "热稳定性"],
    purpose: ["Estimate how stable a protein is at elevated temperatures.", "评估蛋白质受热时的稳定性。"],
  },
  enzymes: {
    domain: "protein", label: ["Enzyme properties", "酶学性质"],
    purpose: ["Estimate turnover number, optimum pH or optimum temperature.", "预测酶的周转数、最适 pH 或最适温度。"],
  },
  localization: {
    domain: "protein", label: ["Cellular localization", "亚细胞定位"],
    purpose: ["Predict cellular location and sorting signals.", "预测亚细胞位置、膜蛋白类别或分选信号。"],
  },
  binding: {
    domain: "protein", label: ["Metal ion binding", "金属离子结合"],
    purpose: ["Assess whether a protein binds metal ions.", "判断蛋白质是否具有金属离子结合能力。"],
  },
  immunogenicity: {
    domain: "protein", label: ["Immunogenicity", "免疫原性"],
    purpose: ["View protein immunogenicity classifications.", "查看蛋白质免疫原性的分类结果。"],
  },
  residue: {
    domain: "sequence", label: ["Residue annotation", "残基注释"],
    purpose: ["View annotations for functional sites and sequence motifs.", "查看功能位点和序列基序的残基级注释。"],
  },
  evolution: {
    domain: "sequence", label: ["Variant effects", "变异效应"],
    purpose: ["Compare predicted effects of amino acid changes.", "比较氨基酸变化对蛋白质的预测影响。"],
  },
  design: {
    domain: "sequence", label: ["Sequence design", "序列设计"],
    purpose: ["Review how sequences relate to protein structures.", "查看蛋白质序列与结构的匹配关系。"],
  },
  admet: {
    domain: "molecule", label: ["Small-molecule ADMET", "小分子 ADMET"],
    purpose: ["Review drug disposition and toxicity predictions.", "查看药物吸收、分布、代谢、排泄与毒性预测。"],
  },
  docking: {
    domain: "molecule", label: ["Molecular docking", "分子对接"],
    purpose: ["View predicted protein–ligand binding poses.", "查看蛋白质与配体的预测结合构象。"],
  },
  foundation: {
    domain: "foundation", label: ["Backbone models", "基础模型"],
    purpose: ["Browse protein representations for training and fine-tuning.", "浏览可用于训练与微调的蛋白质基础模型。"],
  },
  other: {
    domain: "other", label: ["Other tasks", "其他任务"],
    purpose: ["See the purpose and availability of each model.", "查看各模型的用途与可用状态。"],
  },
} as const satisfies Record<string, Task>;

export type TaskKey = keyof typeof tasks;
export const taskOrder = Object.keys(tasks) as TaskKey[];
export const isTask = (key: string): key is TaskKey => Object.prototype.hasOwnProperty.call(tasks, key);

// Only split the catalog's broad function category at known public family
// names. Unrecognized additions remain accessible without a guessed purpose.
const functions = new Map<string, TaskKey>([
  ["ProtSolM", "solubility"], ["DeepSol", "solubility"], ["DeepSoluE", "solubility"],
  ["Thermostability", "stability"],
  ["DLKcat", "enzymes"], ["EpHod", "enzymes"], ["DeepET_Topt", "enzymes"],
  ["DeepLocMulti", "localization"], ["DeepLocBinary", "localization"], ["SortingSignal", "localization"],
  ["MetalIonBinding", "binding"],
  ["VenusVaccine_VirusBinary", "immunogenicity"], ["VenusVaccine_BacteriaBinary", "immunogenicity"],
  ["VenusVaccine_TumorBinary", "immunogenicity"],
]);

export function taskKey(category: string, name: string, kind?: string): TaskKey {
  if (kind === "foundation") return "foundation";
  if (category === "function") return functions.get(name.trim().split(" · ")[0]) ?? "other";
  if (["residue", "evolution", "design", "admet", "docking"].includes(category) && isTask(category)) return category;
  return "other";
}

export function publicTask(card: ModelCard): TaskKey | undefined {
  if (card.visibility !== "public" || card.source !== "platform" || isUtility(card)) return;
  return taskKey(card.category, card.name, card.model_type);
}

export function taskLink(task: TaskKey, enabled = false) {
  return "/models?" + new URLSearchParams({ source: "platform", kind: enabled ? "inference" : "model", task });
}

export function taskPurpose(card: ModelCard, zh: boolean): string | undefined {
  const task = publicTask(card);
  if (!task || task === "other") return;
  return variantPurpose(task, card.name)[zh ? 1 : 0];
}

// Several tasks have distinct outputs. A search for pH should only match
// the families whose descriptions mention it, even within a single task.
export function variantPurpose(task: TaskKey, name: string) {
  const family = name.trim().split(" · ")[0];
  if (functions.get(family) === task) return purposes.get(family) ?? tasks[task].purpose;
  return tasks[task].purpose;
}

const purposes = new Map<string, [string, string]>([
  ["DLKcat", ["Estimate the enzyme turnover number (kcat).", "预测酶的周转数（kcat）。"]],
  ["DeepET_Topt", ["Estimate the optimum temperature for enzyme activity.", "预测酶活性对应的最适温度。"]],
  ["EpHod", ["Estimate the optimum pH for enzyme activity.", "预测酶活性对应的最适 pH。"]],
  ["DeepLocMulti", ["Predict where a protein is found in the cell.", "预测蛋白质在细胞中的位置。"]],
  ["DeepLocBinary", ["Classify a protein as membrane-associated or soluble.", "区分膜蛋白与可溶性蛋白。"]],
  ["SortingSignal", ["Identify cellular sorting signals.", "识别蛋白质分选信号。"]],
]);

// A complete catalog can be partitioned locally. Keep tools and other
// sources visible without counting them as public platform models.
export function plazaByTask(items: ModelCard[], current: string) {
  const groups = new Map<string, ModelCard[]>();
  for (const card of items) {
    const key = publicTask(card) ?? (isUtility(card) ? "tools-" + card.category : "shared");
    const list = groups.get(key);
    if (list) list.push(card);
    else groups.set(key, [card]);
  }
  const keys: string[] = taskOrder.filter(key => groups.has(key));
  for (const key of groups.keys()) if (!isTask(key)) keys.push(key);
  if (current && !groups.has(current)) keys.push(current);
  const visible = current ? groups.get(current) ?? [] : keys.flatMap(key => groups.get(key) ?? []);
  return { keys, visible, count: (key: string) => key ? groups.get(key)?.length ?? 0 : items.length };
}
