import { startTransition, useCallback, useState } from "react";
import { useSearchParams, type NavigateOptions } from "react-router-dom";

/**
 * BrowserRouter commits navigation in a transition. A controlled search input
 * needs its new value in the input event itself, including the active filters
 * used by a following Enter or arrow key. Keep one local snapshot only until
 * that same navigation commits. Back, Forward and deep links then own the URL.
 */
export function useCatalogParams() {
  const [route, navigate] = useSearchParams();
  const [draft, setDraft] = useState<URLSearchParams>();
  const update = useCallback((values: URLSearchParams | Record<string, string>, options?: NavigateOptions) => {
    const next = new URLSearchParams(values);
    setDraft(next);
    startTransition(() => {
      navigate(next, options);
      setDraft(undefined);
    });
  }, [navigate]);
  return [draft ?? route, update] as const;
}
