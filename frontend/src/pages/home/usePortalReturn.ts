import { useEffect } from "react";
import { useLocation, useNavigationType } from "react-router-dom";

type Visit = { key: string; scroll: number; term: string };
// Keep one history entry in memory. A new landing-page visit, another tab
// or a reload should not revive someone else's query.
let previous: Visit | undefined;

export function usePortalReturn() {
  const { key, hash } = useLocation();
  const navigation = useNavigationType();
  const visit = navigation === "POP" && previous?.key === key ? previous : undefined;
  useEffect(() => {
    if (!visit) return;
    const frame = requestAnimationFrame(() => {
      if (window.location.hash === hash) window.scrollTo({ top: visit.scroll, behavior: "instant" });
    });
    return () => cancelAnimationFrame(frame);
  }, [visit, hash]);
  function remember() {
    const search = document.querySelector<HTMLInputElement>("#catalog-search");
    previous = { key, scroll: window.scrollY, term: search?.value || "" };
  }
  return { term: visit?.term || "", remember };
}
