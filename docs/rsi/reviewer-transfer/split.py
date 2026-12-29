"""Count exposure and date ties without looking at forecasts or labels."""
from datetime import date
import sys

from acquire import HERE, WINDOWS, collect, digest, hashed, history, need, pack, save
from check_split import check

SUMMARY = HERE / "overlap.json"
KEYS = ("i", "t", "d", "c")


def assign(old, windows):
    known = {(f, r[f]) for r in old for f in KEYS if r[f]}
    prior = {a for r in old for a in r["aliases"]}
    recorded, duplicates, owners, bad, seen = set(), set(), {}, set(), set()
    for rows in windows:
        for r in rows:
            for f in KEYS:
                if r[f]:
                    pair = (f, r[f])
                    if pair in recorded:
                        duplicates.add(pair)
                    recorded.add(pair)
            for alias in r["aliases"]:
                k = r["aliases"][0]
                other = owners.setdefault(alias, k)
                if k != other:
                    bad.update((k, other))
                if alias in prior:
                    seen.add(k)
    groups, metrics = [], []
    for rows, (lo, hi) in zip(windows, WINDOWS, strict=True):
        membership = {}
        rejected = dict(malformed=0, conflict=0, historical=0, duplicate=0)
        overlap = dict.fromkeys(KEYS, 0)
        hits = 0
        for r in rows:
            keys = {(f, r[f]) for f in KEYS if r[f]}
            repeated = keys & known
            hits += bool(repeated)
            for field, _ in repeated:
                overlap[field] += 1
            if not (r["ok"] and r["aliases"] and r["i"] and r["t"] and r["p"]
                    and lo <= date.fromisoformat(r["p"]) <= hi):
                rejected["malformed"] += 1
            elif r["aliases"][0] in bad:
                rejected["conflict"] += 1
            elif repeated:
                rejected["historical"] += 1
            elif keys & duplicates:
                rejected["duplicate"] += 1
            else:
                membership.setdefault(r["aliases"][0], []).append(
                    (r["p"], hashed("transfer-day/" + r["i"]), r["i"]))
        ordered = {j: [k for _, _, k in sorted(v)] for j, v in membership.items()}
        size = sum(map(len, ordered.values()))
        need(size + sum(rejected.values()) == len(rows))
        groups.append(ordered)
        metrics.append(dict(received=len(rows), matches=overlap, any_match=hits,
                            excluded=rejected, retained=size))
    check(old, windows, groups, seen)
    return groups, seen, metrics


def describe(groups, seen, metrics, windows):
    days = {r["i"]: r["p"] for rows in windows for r in rows}
    def capacity(sizes):
        return {str(c): sum(n >= c for n in sizes) for c in (1, 12, 20, 40)}

    def counts(table):
        return dict(all=capacity(list(table.values())),
                    seen=capacity([n for j, n in table.items() if j in seen]),
                    unseen=capacity([n for j, n in table.items() if j not in seen]))

    both = set(groups[0]) & set(groups[1])
    overlap = counts({j: min(len(g[j]) for g in groups) for j in both})
    periods = []
    for g, info in zip(groups, metrics, strict=True):
        sizes = counts({j: len(ids) for j, ids in g.items()})
        boundaries = [[days[ids[n]] == days[ids[n+1]] for n in (3, 7, 11, 15)]
                      for ids in g.values() if len(ids) >= 20]
        ties = [sum(r[k] for r in boundaries) for k in range(4)]
        periods.append(dict(info, capacity=sizes, ties=ties,
                            strict=sum(not any(r) for r in boundaries)))
    return dict(periods=periods, both=overlap, roster=digest(pack([groups, sorted(seen)])))


def load_roster(write=False):
    data = collect()
    windows = [[row for row, _ in pairs] for pairs in data]
    groups, seen, metrics = assign(history(), windows)
    out = describe(groups, seen, metrics, windows)
    if write:
        save(SUMMARY, out)
    need(SUMMARY.read_bytes() == pack(out))
    return data, groups, seen


if __name__ == "__main__":
    need(sys.argv[1:] in (["--write"], ["--check"]))
    load_roster(sys.argv[1] == "--write")
    print(SUMMARY.read_text("ascii"))
