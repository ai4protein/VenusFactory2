// Count named retrieval resources once, independent of the number of routes,
// records or interfaces. RCSB and PDBe serve the same PDB archive.
// See the binding checks in tests/home-sources.test.mjs.
export const sourceGroups = [
  { id: "protein", zh: "蛋白质与结构", en: "Proteins & structures" },
  { id: "genes", zh: "基因与通路", en: "Genes & pathways" },
  { id: "chemistry", zh: "化合物与医学", en: "Chemistry & medicine" },
  { id: "literature", zh: "文献与预印本", en: "Literature & preprints" },
] as const;

type Group = typeof sourceGroups[number]["id"];
export type SourceView = Group | "data" | "all";

type Resource = { group: Group; name: string; url: string; en: string; zh: string };
export const resources: readonly Resource[] = [
  { group: "protein", name: "UniProt", url: "https://www.uniprot.org/",
    en: "Protein records and annotations", zh: "蛋白质条目与功能注释" },
  { group: "protein", name: "PDB", url: "https://www.rcsb.org/",
    en: "Experimental structures · RCSB and PDBe", zh: "实验结构 · RCSB 与 PDBe" },
  { group: "protein", name: "AlphaFold DB", url: "https://alphafold.ebi.ac.uk/",
    en: "Predicted structure records", zh: "已发布的预测结构" },
  { group: "protein", name: "InterPro", url: "https://www.ebi.ac.uk/interpro/",
    en: "Protein families and domains", zh: "蛋白质家族与结构域" },
  { group: "protein", name: "BRENDA", url: "https://www.brenda-enzymes.org/",
    en: "Enzyme annotations and references", zh: "酶学注释与文献" },
  { group: "protein", name: "STRING", url: "https://string-db.org/",
    en: "Protein association networks", zh: "蛋白质关联网络" },
  { group: "genes", name: "Ensembl", url: "https://www.ensembl.org/",
    en: "Genes and genome annotation", zh: "基因与基因组注释" },
  { group: "genes", name: "NCBI", url: "https://www.ncbi.nlm.nih.gov/gene/",
    en: "Gene and sequence records", zh: "基因与序列记录" },
  { group: "genes", name: "Human Protein Atlas", url: "https://www.proteinatlas.org/",
    en: "Expression across tissues and cells", zh: "组织与细胞表达" },
  { group: "genes", name: "QuickGO", url: "https://www.ebi.ac.uk/QuickGO/",
    en: "Gene Ontology annotations", zh: "基因本体注释" },
  { group: "genes", name: "Reactome", url: "https://reactome.org/",
    en: "Curated pathway records", zh: "人工整理的通路记录" },
  { group: "genes", name: "KEGG", url: "https://www.kegg.jp/",
    en: "Gene and pathway maps", zh: "基因与通路图谱" },
  { group: "chemistry", name: "ChEMBL", url: "https://www.ebi.ac.uk/chembl/",
    en: "Molecules and bioactivity records", zh: "化合物与活性记录" },
  { group: "chemistry", name: "PubChem", url: "https://pubchem.ncbi.nlm.nih.gov/",
    en: "Chemical identities and properties", zh: "化合物标识与性质" },
  { group: "chemistry", name: "Open Targets", url: "https://platform.opentargets.org/",
    en: "Target and disease associations", zh: "靶点与疾病关联" },
  { group: "chemistry", name: "openFDA", url: "https://open.fda.gov/",
    en: "Public FDA datasets", zh: "美国 FDA 公开数据" },
  { group: "literature", name: "PubMed", url: "https://pubmed.ncbi.nlm.nih.gov/",
    en: "Biomedical citations and abstracts", zh: "生物医学文献与摘要" },
  { group: "literature", name: "Europe PMC", url: "https://europepmc.org/",
    en: "Article metadata and access links", zh: "论文记录与全文入口" },
  { group: "literature", name: "OpenAlex", url: "https://openalex.org/",
    en: "Scholarly works and citations", zh: "研究成果与引用关系" },
  { group: "literature", name: "Semantic Scholar", url: "https://www.semanticscholar.org/",
    en: "Paper search and citation links", zh: "论文检索与引文链接" },
  { group: "literature", name: "arXiv", url: "https://arxiv.org/",
    en: "Research preprints", zh: "跨学科预印本" },
  { group: "literature", name: "bioRxiv", url: "https://www.biorxiv.org/",
    en: "Life science preprints", zh: "生命科学预印本" },
];

export function inGroup(group: SourceView) {
  if (group === "all") return resources;
  return resources.filter(item => group === "data" ? item.group !== "literature" : item.group === group);
}
