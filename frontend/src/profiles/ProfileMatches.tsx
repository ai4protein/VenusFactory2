import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useLang } from "../lib/i18n";
import { profileCatalog } from "./intro";

/** Search the public browser library separately. Server pagination stays intact. */
export function ProfileMatches({ term }: { term: string }) {
  const { lang } = useLang();
  const [hit, setHit] = useState<{ query: string; n: number; url: string }>();
  useEffect(() => {
    if (!term) return;
    let active = true;
    void import("./collection").then(({ matchProfiles, profileLink }) => {
      if (!active) return;
      const rows = matchProfiles(term);
      setHit({ query: term, n: rows.length, url: profileLink(term, rows[0]?.id) });
    }).catch(() => { /* The independent server results are still useful. */ });
    return () => { active = false; };
  }, [term]);
  if (!term || hit?.query !== term || !hit.n) return null;
  return <Link className="px-profile-hit" to={`/${lang}${hit.url}`}>
    <span>{lang === "zh" ? `浏览器模型库中有 ${hit.n} 个匹配的 Pfam 模型，前往查看` :
      `Browse matching Pfam profiles (${hit.n} of ${profileCatalog.count})`}</span>
    <span aria-hidden="true">→</span>
  </Link>;
}
