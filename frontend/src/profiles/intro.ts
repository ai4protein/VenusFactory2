import { catalogQuery } from "../lib/catalogSearch";

/** Keep the landing page independent of the model bundle.
 * Counts are checked against the actual registry at test time. */
export const profileCatalog = {
  count: 100,
  references: 229,
  route: "/models/profiles",
} as const;

export function profileDestination(query: string) {
  const value = catalogQuery(query).normalize("NFKC").trim();
  if (!/^(?:PF\d{5}(?:\.\d+)?|IPR\d{6}|Pfam(?:$|[\s:]+.*)|Pfam(?:家族|模型库|模型))$/i.test(value)) return;
  const q = value.replace(/^Pfam[\s:]*(?:家族|模型库|模型)?[\s:]*/i, "");
  return profileCatalog.route + (q ? "?" + new URLSearchParams({ q }) : "");
}
