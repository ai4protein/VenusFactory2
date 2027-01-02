import { useEffect } from "react";
import { useLocation, useNavigationType } from "react-router-dom";

export function focusPageAnchor(target: HTMLElement, atNavigation: Element | null) {
  const { activeElement, body } = target.ownerDocument;
  // A delayed frame must not take focus back from a search box or directory link.
  if (activeElement && activeElement !== body && activeElement !== target &&
      (activeElement !== atNavigation || target.contains(activeElement))) return;
  target.scrollIntoView({ block: "start" });
  if (target.tabIndex >= 0 || target.hasAttribute("tabindex")) {
    target.focus({ preventScroll: true });
  }
}

// A fragment in a shared link may arrive before its lazy route is mounted.
// Only named destinations owned by that route can move focus or scroll.
export function usePageAnchor(destinations: readonly string[]) {
  const { hash, pathname, key, state } = useLocation();
  const transition = useNavigationType();
  useEffect(() => {
    if (transition === "REPLACE" && state?.sourceFilter) return;
    const id = hash.slice(1);
    if (!id || !destinations.includes(id)) return;
    const atNavigation = document.activeElement;
    const frame = requestAnimationFrame(() => {
      const marker = document.getElementById(id);
      const target = marker?.closest<HTMLElement>("[data-page-section]") ?? marker;
      if (!target || window.location.hash !== hash) return;
      focusPageAnchor(target, atNavigation);
    });
    return () => cancelAnimationFrame(frame);
  }, [hash, pathname, key, state, transition, destinations]);
}
