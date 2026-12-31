"""How often did a delayed check identify a decision that later lost on the target?"""
from collections import Counter, defaultdict
import csv
from io import StringIO
import sys

from verify_usage import ARMS, ROOT, artifact, check, valid
from verify_decisions import ERRORS, KINDS, bijection, confirm, turns


def errors(cells, delayed, target):
    """Compare grades of exactly the same action. A tie for best is optimal."""
    delayed, target = Counter(delayed), Counter(target)
    bijection(cells, delayed, target)
    n = sum(cells.values())
    check(n > 0 and delayed["n"] == target["n"] == n)
    check(0 <= delayed["no_alternative"] == target["no_alternative"] <= cells.get(("optimal", "optimal"), 0))
    check(0 <= delayed["equal"] <= delayed["optimal"] - delayed["no_alternative"])
    check(0 <= target["equal"] <= target["optimal"] - target["no_alternative"])
    jointly_best = cells.get(("optimal", "optimal"), 0)
    missed = delayed["optimal"] - jointly_best
    flags = target["optimal"] - jointly_best
    both = n - jointly_best - missed - flags
    check(both == sum(v for (d, t), v in cells.items() if d != "optimal" and t != "optimal"))
    counts = dict(n=n, no_alternative=delayed["no_alternative"], delayed_flat=delayed["equal"],
                  target_flat=target["equal"], jointly_best=jointly_best, only_delayed_error=flags,
                  only_target_error=missed, both_errors=both)
    for error in ERRORS[1:]:
        counts["target_" + error] = target.get(error, 0)
        counts["unflagged_" + error] = cells.get(("optimal", error), 0)
    check(sum(counts["unflagged_" + e] for e in ERRORS[1:]) == missed)
    return counts


def summaries(source, size):
    """Check all margins, then present each turn and all eligible turns together."""
    rows = confirm(source, size)
    pairs = defaultdict(dict)
    for kind, arm, step, first, second, count in source["phases"]:
        pairs[kind, arm, step][first, second] = count
    for kind in KINDS:
        for arm in ARMS:
            total = Counter()
            for t in turns(kind):
                key = kind, "native", arm, -1, arm, t
                rec = errors(pairs.pop((kind, arm, t)), rows[(*key, "delayed")], rows[(*key, "target")])
                yield dict(role=kind, arm=arm, turn=t, **rec)
                total.update(rec)
            check(total["n"] == size * len(turns(kind)))
            yield dict(role=kind, arm=arm, turn="all", **total)
    check(not pairs)


def create(digest):
    files = artifact("results.lock", digest)["public"]
    by_panel = artifact("diagnostics.json", files["diagnostics.json"])
    sample = artifact("outcomes.json", files["outcomes.json"])["assessments"]
    check(by_panel.keys() == sample.keys() == {"same", "other"})
    data = []
    for panel in ("same", "other"):
        a = sample[panel]
        size = a["writers"] * a["pairs"]
        check(size == (1296 if panel == "same" else 1416))
        data.extend(dict(panel=panel, **r) for r in summaries(by_panel[panel], size))
    check(len(data) == 66)
    target = StringIO(newline="")
    writer = csv.DictWriter(target, fieldnames=list(data[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return target.getvalue().encode("ascii")


def run(args):
    check(len(args) == 2 and args[0] in ("--record", "--check") and valid(args[1]))
    data = create(args[1])
    filename = ROOT / "delayed_checks.csv"
    check(filename.resolve() == filename)
    if args[0] == "--record":
        with filename.open("xb") as f:
            f.write(data)
    check(filename.read_bytes() == data)
    print("Verified 66 rows of paired grades across both assessments.")


if __name__ == "__main__":
    run(sys.argv[1:])
