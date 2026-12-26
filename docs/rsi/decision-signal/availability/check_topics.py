"""Read only the unlabeled local projections and print aggregate overlap diagnostics."""
import hashlib
import json
import re
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parent
YEARS = (2017, 2018)


def require(condition):
    if not condition:
        raise ValueError("Incomplete or inconsistent projection")


def maximum_matching(edges):
    """Bipartite augmenting paths, checked with an equal-size vertex cover."""
    neighbors = defaultdict(set)
    for a, b in edges:
        neighbors[a].add(b)
    right = {}

    def augment(a, seen):
        for b in sorted(neighbors[a] - seen):
            if b in seen:
                continue
            seen.add(b)
            if b not in right or augment(right[b], seen):
                right[b] = a
                return True
        return False

    for a in sorted(neighbors):
        augment(a, set())
    require(len(right) == len(set(right.values())))
    require(all((a, b) in edges for b, a in right.items()))
    left = set(neighbors) - set(right.values())
    reached = set()
    pending = list(left)
    while pending:
        for b in neighbors[pending.pop()] - reached:
            reached.add(b)
            require(b in right)
            if right[b] not in left:
                left.add(right[b])
                pending.append(right[b])
    cover = (set(neighbors) - left) | reached
    require(len(cover) == len(right) and all(a in cover or b in cover for a, b in edges))
    return len(right)


def components(nodes, edges):
    graph = {t: set() for t in nodes}
    for a, b in edges:
        graph[a].add(b)
        graph[b].add(a)
    sizes, cross_year = Counter(), Counter()
    pure_counts = {y: dict(topics=0, components=0) for y in YEARS}
    mixed_counts = []
    while graph:
        members = set()
        pending = [next(iter(graph))]
        while pending:
            a = pending.pop()
            if a not in members:
                members.add(a)
                pending.extend(graph.pop(a))
        sizes[len(members)] += 1
        composition = Counter(t[0] for t in members)
        if len(composition) == 2:
            cross_year[len(members)] += 1
            mixed_counts.append([composition[y] for y in YEARS])
        else:
            local = pure_counts[next(iter(composition))]
            local["components"] += 1
            local["topics"] += len(members)
    require(sum(k * n for k, n in sizes.items()) == len(nodes))
    result = dict(n=sum(sizes.values()), size_histogram=dict(sizes), cross_year=dict(cross_year))
    if len({t[0] for t in nodes}) == 2:
        result.update(year_only=pure_counts, mixed_compositions=sorted(mixed_counts))
    return result


def analyze(groups):
    years = {y: set().union(*(groups[t] for t in groups if t[0] == y)) for y in YEARS}
    overlap = {}
    best = {t: 0.0 for t in groups}
    for a, b in combinations(sorted(groups), 2):
        k = len(groups[a] & groups[b])
        if k:
            d = min(len(groups[a]), len(groups[b]))
            overlap[a, b] = k, d
            if a[0] != b[0]:
                best[a] = max(best[a], k / d)
                best[b] = max(best[b], k / d)
    graph = {}
    for cutoff in (0, 5, 10, 20, 30, 50):
        edges = {e for e, (k, d) in overlap.items() if 100 * k >= cutoff * d}
        cross = {(a, b) for a, b in edges if a[0] != b[0]}
        within = {}
        for y in YEARS:
            nodes = {t for t in groups if t[0] == y}
            local = {(a, b) for a, b in edges if a in nodes and b in nodes}
            within[y] = dict(edges=len(local), components=components(nodes, local))
        graph[str(cutoff) + "%" if cutoff else "any"] = dict(
            cross_edges=len(cross), cross_topics=[len({e[i] for e in cross}) for i in (0, 1)],
            maximum_matching=maximum_matching(cross), within=within,
            all_components=components(groups, edges))
    return dict(distinct=[len(years[y]) for y in YEARS],
                shared=len(set.intersection(*years.values())),
                union=len(set.union(*years.values())),
                best_cross_median=[median(v for t, v in best.items() if t[0] == y) for y in YEARS],
                best_cross_max=max(best.values()), graph=graph)


def hashes(ids):
    ledger = ROOT / "metadata.jsonl"
    if not ledger.exists():
        return {}, 0
    pages = {}
    for line in ledger.read_bytes().splitlines(keepends=True):
        if not line.endswith(b"\n"):
            continue
        receipt = json.loads(line)
        if receipt["event"] != "success":
            continue
        i = receipt["page"]
        require(type(i) is int and 0 <= 1000 * i < len(ids) and i not in pages)
        raw = (ROOT / "title-hashes-private" / str(i)).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == receipt["projection"])
        block = json.loads(raw)
        require(len(block) == receipt["count"] and set(block) <= set(map(str, ids[1000*i:1000*i+1000])))
        require(all(re.fullmatch("[0-9a-f]{64}", h) for h in block.values()))
        pages[i] = block
    return {int(k): h for block in pages.values() for k, h in block.items()}, len(pages)


def main():
    roster = json.loads((ROOT / "roster.json").read_bytes())
    groups = defaultdict(set)
    for y in YEARS:
        rows = json.loads((ROOT / f"ids-private-{y}.json").read_bytes())
        for t, p in rows:
            require(type(t) is int and type(p) is int and t > 0 and p > 0)
            groups[y, t].add(p)
        report = roster["years"][str(y)]
        local = [v for t, v in groups.items() if t[0] == y]
        require(len(local) == report["n_topics"])
        require(sum(map(len, local)) == len(rows) == report["pmid_pairs"])
        require(len(set.union(*local)) == report["distinct"])
    counts = Counter(p for papers in groups.values() for p in papers)
    require(len(counts) == roster["distinct_raw"])
    require(sum(n > 1 for n in counts.values()) == roster["recurring_raw"])
    result = dict(years=YEARS, raw_pmids=analyze(groups))
    keys, pages = hashes(sorted(counts))
    result["hash_coverage"] = dict(pages=pages, returned=len(keys), total=len(counts))
    if pages == (len(counts) + 999) // 1000:
        freq = Counter(keys.values())
        result["hash_coverage"].update(alias_sets=sum(v > 1 for v in freq.values()),
                                      aliased_ids=sum(v for v in freq.values() if v > 1))
        titles = {t: {keys[p] for p in v if p in keys} for t, v in groups.items()}
        result["title_hashes"] = analyze(titles)
        result["unique_title_only"] = analyze({t: {h for h in v if freq[h] == 1} for t, v in titles.items()})
        ids_by_year = [set().union(*(groups[t] for t in groups if t[0] == y)) for y in YEARS]
        common_titles = set.intersection(*({keys[p] for p in v if p in keys} for v in ids_by_year))
        via_common_id = {keys[p] for p in set.intersection(*ids_by_year) if p in keys}
        result["hash_coverage"]["shared_without_shared_pmid"] = len(common_titles - via_common_id)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
