/** A separately mounted manual can be one release behind the browser.
 * Upgrade only the stock text in the matching language. Preserve custom editions.
 */
const initialManual = {
  English: "c669edcb24c377c045ec6eb5380b9b38af21a9cce01a94a1b31a7aa5f1743339",
  Chinese: "aad615eff5bc665311d98f9cedc582f6842b6dfadd10687f50ec5c0e36b5c720",
} as const;

export async function includeProfileGuide(remote: string, bundled: string): Promise<string> {
  const normalize = (text: string) => text.replace(/\r\n/g, "\n");
  const guide = normalize(bundled);
  const current = normalize(remote);
  if (current === guide) return remote;
  const previous = guide.replace(/^## [^\n]*Pfam[^\n]*\n[\s\S]*?(?=^## )/m, "");
  if (previous === guide) return remote;
  if (previous === current) return bundled;
  const language = guide.startsWith("# Model Plaza\n") ? "English" :
    guide.startsWith("# 模型广场\n") ? "Chinese" : undefined;
  if (!language || !globalThis.crypto?.subtle || !current.includes("PF00041")) return remote;
  const bytes = new TextEncoder().encode(current);
  const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  const key = Array.from(hash, v => v.toString(16).padStart(2, "0")).join("");
  return key === initialManual[language] ? bundled : remote;
}
