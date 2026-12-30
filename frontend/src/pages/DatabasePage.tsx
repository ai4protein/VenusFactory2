import { useLayoutEffect, useRef } from "react";
import { useLang } from "../lib/i18n";
import { useDocumentMeta } from "../lib/useDocumentMeta";
import { SourceDirectory } from "./home/SourceDirectory";

export default function DatabasePage() {
  const { lang } = useLang();
  const root = useRef<HTMLDivElement>(null);
  useDocumentMeta({ title: lang === "zh" ? "数据库与文献 · VenusFactory2" : "Databases and literature · VenusFactory2" });
  useLayoutEffect(() => {
    root.current?.closest(".vf2-main")?.scrollTo({ top: 0 });
  }, []);
  return <div ref={root} className="database-page"><SourceDirectory lang={lang} workspace /></div>;
}
