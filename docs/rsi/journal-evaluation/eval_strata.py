"""Identity-only sensitivity strata. Never pass group flags to a decision or a writer."""

from collections import Counter
import os
from pathlib import Path
import sys

from eval_inputs import HERE, HOME, IDS, blind, study
from transport import digest, need, pack, write

a = blind.a
STRATA = HERE / "strata.json"
NOTE = HERE / "STRATA.md"


def identity_only():
    """As for journal_allocation.py, permit the source projections, forbid all opened outcomes."""
    private = (blind.PRIVATE, study.directory(study.FIRST), study.directory(study.NEXT))

    def protect(event, args):
        a.source.protect(event, args)
        a.h.verifier.pairing.protected(event, args)
        if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        path = Path(os.path.abspath(os.fsdecode(args[0])))
        if any(path.is_relative_to(parent) for parent in private):
            raise PermissionError("sealed source")
        if (
            path.is_relative_to(HOME)
            and path.suffix in (".jsonl", ".json", ".lock")
            and path.name
            not in {"sample.lock", "frame.json", "panels.json", "identity.lock", "feasibility.json"}
        ):
            raise PermissionError("non-identity record")

    sys.addaudithook(protect)


def tags(earlier, previous, left, right):
    last = max(left)
    start = min(right)
    need(2001 <= last <= start <= 2006)
    return int(earlier in previous), int(last == start)


def partition(flags, ids=IDS):
    need(len(ids) == len(set(ids)) and len(flags) == len(ids))
    index = {}
    for j, (old, tied) in zip(ids, flags, strict=True):
        need(all(type(x) is int and x in (0, 1) for x in (old, tied)))
        index[j] = (old, tied)
    result = {}
    for name, code in (("first_seen", 0), ("previous", 1)):
        result[name] = [j for j in ids if index[j][0] == code]
    for name, code in (("strict_year", 0), ("boundary_tie", 1)):
        result[name] = [j for j in ids if index[j][1] == code]
    result["first_seen_strict_year"] = [j for j in ids if index[j] == (0, 0)]
    return result


def method():
    return dict(
        roster=digest(a.source.plain(a.ROSTER).read_bytes()),
        decision=digest(a.source.plain(NOTE).read_bytes()),
        implementation=digest(a.source.plain(Path(__file__).resolve()).read_bytes()),
    )


def assigned():
    meta = a.public()
    stored = blind.load(STRATA)
    flags = stored["flags"]
    need(pack(stored) == pack(dict(method=method(), flags=flags)))
    groups = partition(flags)
    early = meta["coverage"]["terminal"]
    need(len(groups["previous"]) == early["prior"] == 94)
    need(len(groups["boundary_tie"]) == early["tied"] == 106)
    need(len(groups["first_seen"]) == early["new"] == 43)
    return groups


def derive():
    """Authenticate every source and reconstruct the exact study allocation first."""
    manifest = method()
    facts = a.public()
    members, indicators, flow = a.eligible.process()
    book, stats = a.role.assign(members)
    need(pack(facts["flow"]) == pack(flow))
    need(pack(facts["allocation"]) == pack(stats))
    need(pack(facts["coverage"]) == pack(a.coverage(book, indicators)))
    need(pack(facts["selected"]) == pack(a.role.audit(book, stats, indicators)))
    order = a.role.ordered(book)
    prior = {k for k in order if "old_role" in indicators[k]}
    flags = []
    for j in IDS:
        label = order[j]
        phase, (left, right) = book[label]
        need(phase == 1)
        flags.append(tags(label, prior, [r.year for r in left], [r.year for r in right]))
    need(manifest == method())
    return dict(method=manifest, flags=flags)


def summarize(points, groups, ids=IDS):
    """Report every effect and no inferential subgroup tests. Retain null for empty sets."""
    n = len(ids)
    need(len(points) == 8 and all(len(row) == n for row in points))
    names = sorted(points[0][0])
    results = {}
    for key, units in groups.items():
        chosen = [i for i, j in enumerate(ids) if j in units]
        need(len(chosen) == len(set(units)) == len(units))
        if not chosen:
            results[key] = dict(n=0, effects=None)
            continue
        effects = {}
        for tag in names:
            sums = [sum(row[i][tag] for i in chosen) for row in points]
            per_unit = [sum(row[i][tag] for row in points) for i in chosen]
            signs = Counter((x > 0) - (x < 0) for x in per_unit)
            denominator = (
                8 * len(chosen) * 2_304_000_000 * (3 if tag.startswith("successor/") else 1)
            )
            need(sum(sums) == sum(per_unit))
            effects[tag] = dict(
                numerator=sum(sums),
                denominator=denominator,
                blocks=sums,
                positive_units=signs[1],
                zero_units=signs[0],
                negative_units=signs[-1],
            )
        results[key] = dict(n=len(chosen), effects=effects)
    for x, y in (("first_seen", "previous"), ("strict_year", "boundary_tie")):
        need(sorted(groups[x] + groups[y]) == sorted(ids))
        for name in names:
            overall = sum(row[name] for block in points for row in block)
            need(
                overall
                == sum(results[k]["effects"][name]["numerator"] for k in (x, y) if results[k]["n"])
            )
    return results


if __name__ == "__main__":
    identity_only()
    if sys.argv[1:] == ["--record"]:
        need(not STRATA.exists() and not STRATA.is_symlink())
        write(STRATA, derive())
    elif sys.argv[1:] == ["--recheck"]:
        need(pack(derive()) == a.source.plain(STRATA).read_bytes())
    elif sys.argv[1:] != ["--check"]:
        raise SystemExit("Use --record, --recheck or --check")
    print(
        "identities",
        digest(a.source.plain(STRATA).read_bytes()),
        {key: len(group) for key, group in assigned().items()},
    )
