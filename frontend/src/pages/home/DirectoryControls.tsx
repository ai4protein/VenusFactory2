import type { RefObject } from "react";
import type { Lang } from "../../lib/i18n";

type Controls<K extends string> = {
  scope: "model" | "source";
  lang: Lang;
  description: string;
  placeholder: string;
  filterLabel: string;
  field: RefObject<HTMLInputElement>;
  query: string;
  setQuery: (value: string) => void;
  group: K;
  choose: (id: K) => void;
  options: { id: K; en: string; zh: string; count: number }[];
};

export function DirectoryControls<K extends string>({
  scope, lang, description, placeholder, filterLabel, field, query, setQuery, group, choose, options,
}: Controls<K>) {
  const prefix = scope === "model" ? "supported" : "source";
  const list = `lp-${scope}-list`;
  return <>
    <div className={prefix + "-toolbar"}>
      <p>{description}</p>
      <label className={prefix + "-search"}>
        <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.7" strokeLinecap="round"><circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/></svg>
        <input ref={field} type="search" placeholder={placeholder} aria-label={placeholder} aria-controls={list}
          value={query} onChange={event => setQuery(event.target.value)} maxLength={120} />
      </label>
    </div>
    <div className={`lp-${scope}-filters`} role="group" aria-label={filterLabel}>
      {options.map(f => <button key={f.id} type="button" aria-controls={list}
        aria-pressed={group === f.id} onClick={() => choose(f.id)}>
        {f[lang]} <span>{f.count}</span>
      </button>)}
      <select aria-label={filterLabel} value={group} aria-controls={list}
        onChange={event => choose(event.target.value as K)}>
        {options.map(f => <option key={f.id} value={f.id}>{f[lang]} ({f.count})</option>)}
      </select>
    </div>
  </>;
}
