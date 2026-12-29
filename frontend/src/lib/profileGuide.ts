/** The browser library can ship ahead of the server's separately mounted manual.
 * Prefer this build's tutorial only if the extra Pfam section is the sole change.
 * Custom server text and newer editions always win.
 */
export function includeProfileGuide(remote: string, bundled: string): string {
  const normalize = (text: string) => text.replace(/\r\n/g, "\n");
  const guide = normalize(bundled);
  const previous = guide.replace(/^## [^\n]*Pfam[^\n]*\n[\s\S]*?(?=^## )/m, "");
  return previous !== guide && previous === normalize(remote) ? bundled : remote;
}
