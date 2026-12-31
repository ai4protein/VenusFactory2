import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useLang } from "../lib/i18n";
import { profileCatalog } from "./intro";
import { topicLabel, type ProfileTopic } from "./topics";

type Hit = {
  id: string;
  label: string;
  zh: string;
  topic: ProfileTopic;
  panelSize: number;
  url: string;
};
type Matches = { query: string; count: number; preview: Hit[]; url: string; failed?: boolean };

/** Keep the full catalog off the initial page. Server pagination stays independent. */
export function useProfileSearch(term: string | undefined) {
  const [result, setResult] = useState<Matches>();
  useEffect(() => {
    if (!term) return;
    let active = true;
    void import("./collection").then(({ matchProfiles, profileLink, panelFor, profileTitle, topicOf }) => {
      if (!active) return;
      const rows = matchProfiles(term);
      const preview = rows.slice(0, 3).map(row => ({
        id: row.id, label: row.label, zh: profileTitle(row, true), topic: topicOf(row),
        panelSize: panelFor(row.id).references.size, url: profileLink(term, row.id),
      }));
      setResult({ query: term, count: rows.length, preview, url: profileLink(term) });
    }).catch(() => {
      if (active) setResult({ query: term, count: 0, preview: [], url: profileCatalog.route, failed: true });
    });
    return () => { active = false; };
  }, [term]);
  return term && result?.query === term ? result : undefined;
}

export function ProfileMatches({ term, result }: { term: string; result?: Matches }) {
  const { lang } = useLang();
  const zh = lang === "zh";
  if (!term) return <Link className="px-profile-hit" to={`/${lang}${profileCatalog.route}`}>
    <span>{zh
      ? `按功能浏览 ${profileCatalog.count} 个 Pfam 结构域与家族模型 · 浏览器内计算`
      : `Browse ${profileCatalog.count} Pfam family and domain profiles by function · Runs in your browser`}</span>
    <span aria-hidden="true">→</span>
  </Link>;
  if (result?.failed) return <p role="status" className="mp-muted">
    {zh ? "未能加载 Pfam 索引。请刷新页面重试。" : "Could not load the Pfam index. Refresh to retry."}
  </p>;
  if (!result?.count) return null;
  return <div className="px-profile-results" role="group" aria-label={zh ? "匹配的 Pfam 模型" : "Matching Pfam profiles"}>
    {result.preview.map(row => <Link key={row.id} className="px-profile-hit" to={`/${lang}${row.url}`}>
      <span>
        <strong><code>{row.id}</code> {zh ? row.zh : row.label}</strong>
        <small>{topicLabel(row.topic, zh)} · {zh
          ? `${row.panelSize} 条人类参考记录 · 浏览器内计算`
          : `${row.panelSize} human references · Runs in your browser`}</small>
      </span>
      <span aria-hidden="true">→</span>
    </Link>)}
    {result.count > result.preview.length && <Link className="px-profile-all" to={`/${lang}${result.url}`}>
      {zh ? `查看全部 ${result.count} 个 Pfam 匹配项` : `View all ${result.count} matching Pfam profiles`} →
    </Link>}
  </div>;
}
