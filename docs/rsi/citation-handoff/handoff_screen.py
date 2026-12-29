"""Reconcile article membership before any decisions or new XML requests."""
from collections import Counter, defaultdict
import json
import sys

import handoff_reconcile as frame
import history_guard as history
from handoff_population import PRIVATE, ROOT
from identity import key
from legacy import offline
import screen
from transport import digest, need, pack, write

BINDING = ROOT / "screen.lock"
SUMMARY = ROOT / "screening.json"
POOL = PRIVATE / "eligible.json"
MATCH = ("i", "c", "d", "t", "ascii")
SOURCE = ("history_guard.py", "handoff_screen.py", "test_handoff_screen.py", "SCREEN.md")


def in_both_frames(past, current, fields):
    """Calculate each overlap before filtering anything from either frame."""
    reasons = defaultdict(list)
    for field in fields:
        old = {r[field] for r in past if r[field]}
        repeated = Counter(r[field] for r in current if r[field])
        for i, r in enumerate(current):
            value = r[field]
            if value and value in old:
                reasons[i].append("title_frame_" + field)
            if value and repeated[value] > 1:
                reasons[i].append("repeat_" + field)
    return reasons


def journals(old, rows):
    """Relink both frames, including withheld records and recovered XML serials."""
    groups = screen.components([*old.frame, *rows])
    n = len(old.frame)
    flags = defaultdict(set)
    for k, row in zip(groups[:n], old.frame, strict=True):
        if k:
            flags[k].add("metadata")
            flags[k].update(old.roles.get(row["i"], ()))
    need(all("scheduled" in v for v in flags.values() if v & {"requested", "selected"}))
    return groups[n:], flags


def periods(pool):
    by = [defaultdict(set), defaultdict(set)]
    for r in pool:
        by[int(r["date"][:4] > "2021")][r["cluster"]].add(r["date"])
    a, b = [{g for g, dates in p.items() if len(dates) >= 2} for p in by]
    return dict(
        papers=len(pool), journals=len(set(by[0]) | set(by[1])),
        early=len(a), late=len(b), both=len(a & b), either=len(a | b),
        late_only=len(b - a), early_only=len(a - b),
    )


def admit(old, current, legacy):
    need(all(type(r.get("withheld")) is bool for r in current))
    target_tags = set().union(*old.markers)
    groups, roles = journals(old, current)
    repeats = in_both_frames(old.frame, current, MATCH)
    losses, overlaps, labels = Counter(), Counter(), Counter()
    years = defaultdict(Counter)
    pool = []
    for idx, (row, component) in enumerate(zip(current, groups, strict=True)):
        if not row["withheld"]:
            need(row["date"] and "2018" <= row["date"][:4] <= "2024")
        role = roles.get(component, set())
        labels.update(role)
        reasons = []
        if row["withheld"]:
            reasons.append("withheld")
        if not screen.valid(row):
            reasons.append("incomplete")
        reasons.extend(repeats.get(idx, ()))
        reasons.extend("history_" + k for k in screen.prior(row, legacy))
        if key("med/" + row["i"]) in target_tags:
            reasons.append("past_citation")
        if "pilot" in role:
            reasons.append("pilot_journal")
        if "scheduled" in role:
            reasons.append("scheduled_journal")
        overlaps.update(reasons)
        state = reasons[0] if reasons else "eligible"
        losses[state] += 1
        years[row["date"][:4] or "missing"][state] += 1
        if not reasons:
            need(component and not role.difference({"metadata"}))
            pool.append(dict(row, cluster=component, in_metadata=bool(role)))
    pool.sort(key=lambda x: (x["cluster"], x["date"], x["i"]))
    need(sum(losses.values()) == len(current) and losses["eligible"] == len(pool))
    for field in MATCH:
        need(len(pool) == len({r[field] for r in pool}))
    links = {g: sorted(v) for g, v in roles.items() if v}
    facts = dict(
        n=len(current), steps=losses, any_overlap=overlaps, journals_in_rows=labels,
        prior_components=Counter(k for v in links.values() for k in v),
        years=years, roles=digest(pack(links)), volume=periods(pool),
        metadata_only=periods([r for r in pool if r["in_metadata"]]),
        new=periods([r for r in pool if not r["in_metadata"]]), projection=digest(pack(pool)),
    )
    return pool, facts


def binding():
    return dict(amendment=frame.seal(), code={k: digest((ROOT / k).read_bytes()) for k in SOURCE},
                previous=history.blind.pin(),
                filters={p.name: digest(p.read_bytes()) for p in (screen.REPORT, screen.RECENT)})


def seal():
    raw = BINDING.read_bytes()
    need(raw == pack(binding()))
    return digest(raw)


def load():
    summary = json.loads(SUMMARY.read_bytes())
    need(summary["protocol"] == seal())
    need(not POOL.is_symlink() and POOL.is_file())
    material = POOL.read_bytes()
    need(digest(material) == summary["projection"])
    return json.loads(material)


def run(save):
    sys.addaudithook(offline)
    if save:
        need(not SUMMARY.exists() and not POOL.exists())
    method = seal()
    counts = history.complete_ledgers()
    current = frame.collect()
    print("metadata rows", len(current), flush=True)
    prior = history.rebuild()
    legacy = screen.index(current)
    pool, facts = admit(prior, current, legacy)
    facts.update(
        protocol=method, requests=counts, history=prior.audit,
        continued={p.name: digest(p.read_bytes()) for p in (frame.EVENTS, frame.PAGES)},
    )
    need(method == seal())
    if save:
        write(POOL, pool)
        write(SUMMARY, facts)
    need(pack(facts) == SUMMARY.read_bytes() and load() == pool)
    print("historical identity counts", prior.audit["counts"])
    for k in ("steps", "volume", "metadata_only", "new"):
        print(k, facts[k])


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--freeze"]:
        need(not any(p.exists() for p in (POOL, BINDING, SUMMARY)))
        write(BINDING, binding())
        print("Bound exclusions", seal())
    elif args in (["--build"], ["--check"]):
        run(args == ["--build"])
    else:
        raise SystemExit("Use --freeze, --build or --check")
