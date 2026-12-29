import { useLocation, useNavigate } from "react-router-dom";
import { LangLink } from "../../components/LangLink";
import { type Lang } from "../../lib/i18n";
import { inGroup, sourceGroups, type SourceView } from "../../lib/sourceDirectory";
import { Arrow } from "./Arrow";

const destinations: Record<SourceView, string> = {
  protein: "sources", data: "databases", literature: "literature",
  genes: "source-genes", chemistry: "source-chemistry", all: "source-list",
};
export const RESOURCE_TARGETS = Object.values(destinations);

export function SourceDirectory({ lang }: { lang: Lang }) {
  const zh = lang === "zh";
  const navigate = useNavigate();
  const { pathname, search, hash } = useLocation();
  const group = (Object.keys(destinations) as SourceView[]).find(id => destinations[id] === hash.slice(1)) || "protein";
  function choose(id: SourceView) {
    // Share a stable address without jumping away from a keyboard-operated
    // filter or adding a history entry for every change.
    navigate({ pathname, search, hash: "#" + destinations[id] }, { replace: true, state: { sourceFilter: true } });
  }
  const filters = [
    { id: "all", zh: "全部", en: "All" },
    { id: "data", zh: "数据库与数据服务", en: "Data resources" },
    ...sourceGroups,
  ] as const;
  const visible = inGroup(group);

  return <section className="lp-sources" data-page-section="" id="sources" tabIndex={-1} aria-labelledby="lp-source-title">
    {RESOURCE_TARGETS.filter(id => id !== "sources").map(id => <span id={id} key={id} className="lp-marker" />)}
    <div className="landing-wrap">
      <div className="landing-section-heading">
        <div><p className="landing-eyebrow">{zh ? "证据来源" : "Evidence sources"}</p>
          <h2 id="lp-source-title">{zh ? "数据库与文献" : "Databases and literature"}</h2>
        </div>
        <LangLink className="landing-text-link" to="/manual/data">{zh ? "检索指南" : "Search guide"}<Arrow /></LangLink>
      </div>
      <p className="lp-summary">{zh
        ? "在 Agent 中按名称查询已开启的来源，或从这里访问原始数据库。Researcher 报告会列出所用证据与引用。"
        : "Ask Agent to search an enabled source by name, or use the links below to visit the original resource. Researcher reports include evidence and citations."}</p>
      <div className="lp-source-filters" role="group" aria-label={zh ? "筛选来源" : "Filter sources"}>
        {filters.map(f => <button key={f.id} type="button" aria-controls="lp-source-list"
          aria-pressed={group === f.id} onClick={() => choose(f.id)}>
          {f[lang]} <span>{inGroup(f.id).length}</span>
        </button>)}
      </div>
      <ul className="lp-source-list" id="lp-source-list" aria-labelledby="lp-source-title">
        {visible.map(item => <li key={item.name}>
          <a href={item.url} target="_blank" rel="noreferrer">
            <strong>{item.name}</strong><span>{item[lang]}</span><Arrow diagonal />
          </a>
        </li>)}
      </ul>
      <p className="lp-source-note">{zh
        ? "按来源名称去重。RCSB 与 PDBe 合计为一个 PDB 档案。文献服务的收录范围可能重叠。"
        : "Each source is listed once. RCSB and PDBe share one PDB archive. Literature indexes may cover the same papers."}</p>
    </div>
  </section>;
}
