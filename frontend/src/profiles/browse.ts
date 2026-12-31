import { matchProfiles, topicOf, type Profile } from "./collection";

function counts(profiles: Profile[], key: (entry: Profile) => string) {
  const result = new Map<string, number>();
  for (const model of profiles) {
    const id = key(model);
    result.set(id, (result.get(id) ?? 0) + 1);
  }
  return result;
}

/** Keep the other filter and search term when counting each facet. */
export function browseProfiles(term: string, kind: string, topic: string) {
  const byType = matchProfiles(term, kind);
  const byTopic = topic ? matchProfiles(term, "", topic) : kind ? matchProfiles(term) : byType;
  const rows = topic ? byType.filter(model => topicOf(model) === topic) : byType;
  return { rows, kinds: counts(byTopic, model => model.kind), topics: counts(byType, topicOf) };
}

export const PAGE_SIZE = 36;

/** Page is derived from the selected accession, so deep links, filters and
 * back/forward navigation never carry a stale page number. */
export function profilePage(rows: Profile[], selected: string | null) {
  const index = selected === null ? 0 : rows.findIndex(row => row.id === selected);
  const start = Math.max(0, Math.floor(index / PAGE_SIZE) * PAGE_SIZE);
  return {
    current: rows[index],
    start,
    previous: rows[start - PAGE_SIZE]?.id,
    next: rows[start + PAGE_SIZE]?.id,
    page: rows.slice(start, start + PAGE_SIZE),
  };
}
