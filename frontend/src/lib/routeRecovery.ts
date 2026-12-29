// A rejected module is cached by React.lazy for the lifetime of the document.
// Only an explicit subsequent visit to that failed destination should bypass
// client routing. Never refresh automatically or save query terms.
const rejected = new Set<string>();

export function markFailedRoute(pathname: string, error: unknown) {
  const text = error instanceof Error ? error.message : "";
  if (/dynamically imported module|importing a module script|loading chunk|preload CSS|module script failed/i.test(text)) {
    rejected.add(pathname.split(/[?#]/, 1)[0]);
  }
}

export function needsPageLoad(target: string) {
  return target.startsWith("/") && !target.startsWith("//") && rejected.has(target.split(/[?#]/, 1)[0]);
}
