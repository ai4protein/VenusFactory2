import { useEffect, useRef } from "react";
import type { ModelBrowse } from "../../lib/supportedModels";
import { useLocation, useNavigationType } from "react-router-dom";

type Visit = { key: string; scroll: number; expanded: boolean; term: string; models?: ModelBrowse };
// Keep one history entry in memory. A new landing-page visit, another tab
// or a reload should not revive someone else's query.
let previous: Visit | undefined;

export function usePortalReturn() {
  const { key, hash } = useLocation();
  const navigation = useNavigationType();
  const visit = navigation === "POP" && previous?.key === key ? previous : undefined;
  const models = useRef<ModelBrowse | undefined>(visit?.models);
  useEffect(() => {
    if (!visit) return;
    const frame = requestAnimationFrame(() => {
      if (window.location.hash === hash) window.scrollTo({ top: visit.scroll, behavior: "instant" });
    });
    return () => cancelAnimationFrame(frame);
  }, [visit, hash]);
  function remember() {
    const search = document.querySelector<HTMLInputElement>("#catalog-search");
    previous = { key, models: models.current, scroll: window.scrollY, expanded: document.getElementById("resource-panel")?.hidden === false, term: search?.value || "" };
  }
  return { models, expanded: visit?.expanded, term: visit?.term || "", remember };
}
