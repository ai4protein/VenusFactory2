// Run from the frontend directory with Node 24. Inspect stdout before updating
// src/lib/hostedCatalog.json. Retain public counts, names, categories and flags.
import { readPublicCatalog } from "../src/lib/platformCoverage.ts";

const base = "https://venusfactory.bio/api/model-platform";
let cookie;
async function page(path) {
  const headers = { Accept: "application/json" };
  if (cookie) headers.Cookie = cookie;
  const response = await fetch(base + path, { redirect: "error", headers, signal: AbortSignal.timeout(20000) });
  if (!response.ok) throw new Error("Catalog request failed (" + response.status + ")");
  const issued = response.headers.getSetCookie().map(s => s.split(";")[0]).filter(s => /^[\w-]+=[0-9a-f]{64}$/.test(s));
  if (issued.length === 1) cookie = issued[0];
  return response.json();
}
const catalog = await readPublicCatalog(page);
console.log(JSON.stringify({ date: new Date().toISOString().slice(0, 10), ...catalog }, null, 2));
