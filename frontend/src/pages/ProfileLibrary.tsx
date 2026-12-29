import { useEffect, useMemo, useRef, useState } from "react";
import { useCatalogParams } from "../lib/useCatalogParams";
import { useLang } from "../lib/i18n";
import { useDocumentMeta } from "../lib/useDocumentMeta";
import { catalogQuery } from "../lib/catalogSearch";
import {
  examples, initialReference, listPosition, matchProfiles, profiles,
  profileTitle, profileTypes, registry, typeLabel,
} from "../profiles/collection";
import { ProfileInspector } from "../profiles/ProfileInspector";
import "./ProfileLibrary.css";

export function ProfileLibrary() {
  const { lang } = useLang();
  const zh = lang === "zh";
  const [params, setParams] = useCatalogParams();
  const q = catalogQuery(params.get("q") || "");
  const rawKind = params.get("type") || "";
  const kind = Object.prototype.hasOwnProperty.call(profileTypes, rawKind) ? rawKind : "";
  const rawId = params.get("profile");
  const rawEntry = params.get("entry");
  const rows = useMemo(() => matchProfiles(q, kind), [q, kind]);
  const current = rawId === null ? rows[0] : rows.find(m => m.id === rawId);
  const invalid = rawId !== null && !current;
  const entry = rawEntry ?? (current && initialReference(current, q));
  const search = useRef<HTMLInputElement>(null);
  const detail = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const [moving, setMoving] = useState<{ id: string; keyboard: boolean }>();

  function reset() {
    setMoving(undefined);
    setParams({});
    search.current?.focus();
  }

  function choose(id: string, keyboard: boolean) {
    change({ profile: id, entry: "" });
    setMoving({ id, keyboard });
  }

  useDocumentMeta({
    title: (zh ? "Pfam 模型库" : "Pfam profiles") + (current ? " · " + current.name : "") + " | VenusFactory2",
    description: zh ? "用已审阅的人类蛋白参考记录，在浏览器中计算 Pfam 结构注释模型的匹配得分。" :
      "Score reviewed human reference records with a collection of Pfam profiles in your browser.",
  });

  function change(next: Record<string, string>, replace = false) {
    const p = new URLSearchParams(params);
    for (const k of Object.keys(next)) {
      if (next[k]) p.set(k, next[k]);
      else p.delete(k);
    }
    setParams(p, { replace, preventScrollReset: true });
  }

  useEffect(() => {
    const host = list.current;
    const item = host?.querySelector<HTMLElement>('button[aria-pressed="true"]');
    if (!host || !item) return;
    const a = item.getBoundingClientRect(), b = host.getBoundingClientRect();
    if (a.top < b.top || a.bottom > b.bottom) host.scrollTop += a.top - b.top;
  }, [q, kind, current?.id]);

  useEffect(() => {
    if (!moving || moving.id !== current?.id || !detail.current || !list.current) return;
    const control = detail.current.querySelector<HTMLSelectElement>("#pf-example");
    if (!control) return;
    const top = detail.current.getBoundingClientRect().top;
    const stacked = top >= list.current.getBoundingClientRect().bottom - 1;
    if (moving.keyboard) control.focus({ preventScroll: true });
    else if (stacked) detail.current.focus({ preventScroll: true });
    if (stacked) detail.current.scrollIntoView({ block: "start" });
    else if (moving.keyboard) control.scrollIntoView({ block: "nearest" });
    setMoving(undefined);
  }, [moving, current?.id, entry]);

  return <section className="pf-view" aria-labelledby="profile-heading">
    <div className="pf-header">
      <div>
        <h2 id="profile-heading">{zh ? "Pfam 模型库" : "Pfam profile library"}</h2>
        <p>{zh
          ? `用 ${profiles.size} 个隐马尔可夫模型比对 ${examples.size} 条经 UniProt 审阅的人类蛋白记录。`
          : `Compare one of ${profiles.size} profile hidden Markov models with ${examples.size} reviewed human proteins from UniProt.`}</p>
      </div>
      <span className="pf-local"><i aria-hidden="true"/>{zh ? "浏览器内计算 · 不消耗额度" : "Runs in your browser · No quota"}</span>
    </div>
    <div className="pf-grid">
      <section className="pf-index" aria-label={zh ? "模型列表" : "Profile list"}>
        <div className="pf-search">
          <svg aria-hidden="true" width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.7">
            <circle cx="8" cy="8" r="6"/><path d="m12.5 12.5 5 5"/>
          </svg>
          <input ref={search} type="search" autoComplete="off" maxLength={200}
            onKeyDown={e => {
              if (e.key !== "Enter" || e.nativeEvent.isComposing) return;
              const term = catalogQuery(e.currentTarget.value);
              const selected = term === q ? current : matchProfiles(term, kind)[0];
              if (!selected) return;
              change({ q: term, profile: selected.id, entry: "" });
              setMoving({ id: selected.id, keyboard: true });
            }}
            aria-label={zh ? "搜索 Pfam 模型" : "Search Pfam profiles"}
            placeholder={zh ? "家族、基因、PF/IPR 编号" : "Family, gene or PF/IPR ID"}
            value={q} onChange={e => change({ q: e.target.value, profile: "", entry: "" }, true)}/>
        </div>
        <div className="pf-controls">
          <select value={kind} aria-label={zh ? "条目类型" : "Entry type"}
            onChange={e => change({ type: e.target.value, profile: "", entry: "" }, true)}>
            <option value="">{zh ? "所有类型" : "All types"}</option>
            {Object.keys(profileTypes).map(k =>
              <option value={k} key={k}>{typeLabel(k, zh)} · {registry.profiles.filter(m => m.kind === k).length}</option>)}
          </select>
          <span role="status">{rows.length} / {profiles.size}</span>
          {(q || kind || invalid) && <button className="pf-link" onClick={reset}>{zh ? "重置" : "Reset"}</button>}
        </div>
        <div className="pf-list" ref={list} role="group"
          aria-label={zh ? "用上下方向键选择模型，回车进入参考记录" : "Use arrow keys to select a profile and Enter to choose a reference"}>
          {rows.map((row, i) => <button key={row.id} aria-pressed={current?.id === row.id}
            tabIndex={(current || rows[0]).id === row.id ? 0 : -1}
            onKeyDown={event => {
              if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
              const next = listPosition(event.key, i, rows.length);
              if (next === undefined) return;
              event.preventDefault();
              const button = list.current?.querySelectorAll("button")[next];
              button?.focus({ preventScroll: true });
              change({ profile: rows[next].id, entry: "" }, true);
            }}
            onClick={e => choose(row.id, e.detail === 0)}>
            <span className="pf-row-id"><strong>{row.name}</strong><code>{row.id}</code></span>
            <span className="pf-row-name">{profileTitle(row, zh)}</span>
          </button>)}
        </div>
      </section>
      <div ref={detail} className="pf-detail" tabIndex={-1}>
        {current && entry && examples.has(entry)
          ? <ProfileInspector key={current.id} profile={current} entry={entry}
              select={id => change({ entry: id, profile: current.id }, true)}/>
          : <div className="pf-unavailable" role="status">
              <h3>{!current && !invalid
                ? (zh ? "没有匹配的家族模型" : "No matching profiles")
                : (zh ? "找不到该模型或参考记录" : "Profile or reference unavailable")}</h3>
              <p>{zh ? "请检查编号，或重新浏览模型库。" : "Check the accession or browse the full library."}</p>
              <button className="pf-action" onClick={reset}>{zh ? "查看全部模型" : "Browse all profiles"}</button>
            </div>}
      </div>
    </div>
  </section>;
}
