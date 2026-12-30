import { useRef, useState } from "react";
import { ResearchMark } from "../../components/ResearchMark";
import { useLocation, useNavigate } from "react-router-dom";
import { LangLink } from "../../components/LangLink";
import { type Lang } from "../../lib/i18n";
import { inGroup, sourceGroups, type SourceView } from "../../lib/sourceDirectory";
import { Arrow } from "./Arrow";
import "./SourceDirectory.css";

const destinations: Record<SourceView, string> = {
  protein: "sources", data: "databases", literature: "literature",
  genes: "source-genes", chemistry: "source-chemistry", all: "source-list",
};
export const RESOURCE_TARGETS = Object.values(destinations);

export function SourceDirectory({ lang, workspace = false }: { lang: Lang; workspace?: boolean }) {
  const zh = lang === "zh";
  const navigate = useNavigate();
  const { pathname, search, hash } = useLocation();
  const [query, setQuery] = useState("");
  const searchField = useRef<HTMLInputElement>(null);
  const Heading = workspace ? "h1" : "h2";
  const group = (Object.keys(destinations) as SourceView[]).find(id => destinations[id] === hash.slice(1)) || "data";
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
  const term = query.trim().toLowerCase();
  const matches = (id: SourceView) => inGroup(id).filter(item =>
    [item.name, item.en, item.zh].some(value => value.toLowerCase().includes(term)));
  const visible = matches(group);
  const otherMatches = term ? matches("all").length - visible.length : 0;
  const filterLabel = zh ? "筛选来源" : "Filter sources";
  const placeholder = zh ? "查找数据库或文献来源" : "Find a source";
  const label = zh ? "数据库与文献" : "Databases and literature";
  const options = filters.map(f => ({ ...f, count: matches(f.id).length }));

  return <section className="lp-sources" data-page-section="" id="sources" tabIndex={-1} aria-labelledby="lp-source-title">
    {!workspace && RESOURCE_TARGETS.filter(id => id !== "sources").map(id => <span id={id} key={id} className="lp-marker" />)}
    <div className={workspace ? "source-body" : "source-body landing-wrap"}>
      <div className="source-heading">
        <Heading id="lp-source-title">{workspace && <ResearchMark kind="database" />}{label}</Heading>
        <LangLink className="source-guide" to="/manual/data">{zh ? "检索指南" : "Search guide"}<Arrow /></LangLink>
      </div>
      <div className="source-toolbar">
        <p>{zh ? "选择来源访问原站，或在 Agent 中按名称检索已启用的来源。"
          : "Open a source directly or ask Agent to search an enabled source by name."}</p>
        <label className="source-search">
          <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
            strokeWidth="1.7" strokeLinecap="round"><circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/></svg>
          <input ref={searchField} type="search" placeholder={placeholder} aria-label={placeholder} aria-controls="lp-source-list"
            value={query} onChange={event => setQuery(event.target.value)} maxLength={120} />
        </label>
      </div>
      <div className="lp-source-filters" role="group" aria-label={filterLabel}>
        {options.map(f => <button key={f.id} type="button" aria-controls="lp-source-list"
          aria-pressed={group === f.id} onClick={() => choose(f.id)}>
          {f[lang]} <span>{f.count}</span>
        </button>)}
        <select aria-label={filterLabel} value={group} aria-controls="lp-source-list"
          onChange={event => choose(event.target.value as SourceView)}>
          {options.map(f => <option key={f.id} value={f.id}>{f[lang]} ({f.count})</option>)}
        </select>
      </div>
      <span className="source-count" role="status">
        {zh ? `找到 ${visible.length} 个来源` : `${visible.length} ${visible.length === 1 ? "source" : "sources"}`}
      </span>
      <ul className="lp-source-list" id="lp-source-list" data-group={group} aria-labelledby="lp-source-title">
        {visible.map(item => <li key={item.name}>
          <a href={item.url} target="_blank" rel="noreferrer">
            <strong>{item.name}</strong><Arrow diagonal /><span>{item[lang]}</span>
          </a>
        </li>)}
      </ul>
      {otherMatches > 0 ? <div className="source-empty">
        <button type="button" onClick={() => { choose("all"); searchField.current?.focus(); }}>
          {zh ? `其他分类还有 ${otherMatches} 个匹配来源，查看全部`
            : `Show ${otherMatches} more ${otherMatches === 1 ? "match" : "matches"} in other categories`}
        </button>
      </div> : visible.length === 0 && <div className="source-empty">
        <p>{zh ? "没有匹配的来源。" : "No matching sources."}</p>
        <button type="button" onClick={() => { setQuery(""); choose("all"); searchField.current?.focus(); }}>
          {zh ? "显示全部来源" : "Show all sources"}
        </button>
      </div>}
      <p className="lp-source-note">{zh
        ? "RCSB 与 PDBe 共享 PDB 档案，合计为一个来源。不同文献库可能收录同一篇论文。"
        : "RCSB and PDBe share one PDB archive. Literature indexes may cover the same papers."}</p>
    </div>
  </section>;
}
