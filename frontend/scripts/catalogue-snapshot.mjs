// Run from the frontend directory with Node 24. Inspect stdout before updating
// src/lib/hostedCatalog.json. Retain public counts, names, categories and flags.
import { readPublicCatalog } from "../src/lib/platformCoverage.ts";

const base = "https://venusfactory.bio/api/model-platform";

// Use one anonymous session per read, including all pages of that read.
export async function fetchSnapshot(request = fetch) {
  let cookie;
  async function page(path) {
    const headers = { Accept: "application/json" };
    if (cookie) headers.Cookie = cookie;
    const response = await request(base + path, { redirect: "error", headers, signal: AbortSignal.timeout(20000) });
    if (!response.ok) throw new Error("Catalog request failed (" + response.status + ")");
    const issued = response.headers.getSetCookie()
      .map(s => s.split(";")[0]).filter(s => /^[\w-]+=[0-9a-f]{64}$/.test(s));
    if (issued.length === 1) cookie = issued[0];
    return response.json();
  }
  const catalog = await readPublicCatalog(page);
  return { date: new Date().toISOString().slice(0, 10), ...catalog };
}

if (import.meta.main) {
  if (process.argv.length !== 2) throw new Error("Use node frontend/scripts/catalogue-snapshot.mjs");
  console.log(JSON.stringify(await fetchSnapshot(), null, 2));
}
