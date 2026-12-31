"""Pair delayed and target grades of actions recorded during the original study."""
import csv
from io import StringIO
import sys

from archive_client import HERE, document, need, pack, put, read, sha
import assessment_inputs as source
import choice_archive as archive
import read_signal as public
from paired_edits import quality

PLAN = "6914dd289e5901c05d2e5299e78598e2bf530591c4d75089f08a23575ba35399"
SAMPLE = "d0318f6ff2a332a3510398ade11014aa4ce91460ae100d7b0a7090591ee6fecc"


def intersect(first, second):
    """Enumerate the best delayed scores. Break their ties in both directions."""
    need(first.action == second.action)
    pairs = tuple((x, y) for x, y in zip(first.values, second.values, strict=True) if x is not None)
    need(all((x is None) == (y is None) for x, y in zip(first.values, second.values, strict=True)))
    best = max(x for x, _ in pairs)
    need(best <= 2)
    maximum = max(y for _, y in pairs)
    winners = [y for x, y in pairs if x == best]
    if first.regret:
        grade = "flag"
    elif len(pairs) == 1:
        grade = "only"
    elif len(winners) == len(pairs):
        grade = "flat"
    elif len(winners) > 1:
        grade = "joint"
    else:
        grade = "strict"
    return grade, maximum - max(winners), maximum - min(winners), int(min(y for _, y in pairs) == maximum)


def compare(a, b, vote):
    """Use pairwise dominance to check both the grade and the bound."""
    legal = [i for i in range(3) if b[i] is not None]
    leaders = [j for j in legal if all(a[j] >= a[k] for k in legal)]
    deficits = [max(b[j] - b[k] for j in legal) for k in leaders]
    flat = len({b[i] for i in legal}) == 1
    higher = any(a[i] > a[vote] for i in legal)
    equal = any(a[i] == a[vote] for i in legal if i != vote)
    lower = any(a[i] < a[vote] for i in legal)
    category = ("only" if len(legal) == 1 else "flag" if higher else
                "flat" if not lower else "joint" if equal else "strict")
    return category, min(deficits), max(deficits), int(flat)


def update(counts, d, y, verify=False):
    grade, low, high, flat = intersect(d, y)
    if verify:
        need(compare(d.values, y.values, d.action) == (grade, low, high, flat))
    counts["n"] += 1
    counts["target_flat"] += flat
    counts["delayed_loss"] += d.regret
    counts["target_loss"] += y.regret
    counts["disjoint"] += int(low > 0)
    counts["min_loss"] += low
    counts["max_loss"] += high
    counts["delayed_" + d.error] += 1
    field = y.error + "_" + grade
    counts[field] += 1
    counts[field + "_loss"] += y.regret


def join(one, two):
    active = tuple(zip(one, two, strict=True))
    need(all(a.action == b.action for a, b in active))
    return active


def cases(rows, truth):
    base = rows["common"]
    need(set(rows["edits"]) == set(public.ARMS))
    for name in public.ARMS:
        item = rows["edits"][name]
        observed = quality.actions(base, item)
        target = quality.actions(base, item, truth)
        for k, d, y in zip(("active", "authority"), observed, target, strict=True):
            yield name, k, join(d, y)
        need(len(item["judgment"]) == 2)
        for index, choices in enumerate(item["judgment"], 1):
            for letter, votes in zip(("J", "Z"), choices, strict=True):
                yield name, letter + str(index), join(quality.held(base, votes), quality.held(base, votes, truth))


def summarize(groups, matches, records, verify=False):
    raw = {key: dict.fromkeys(public.COLUMNS, 0) for key in public.entries()}
    for key, (n, writers) in zip(sorted(matches), records, strict=True):
        need(key == n and len(writers) == 12)
        reference, _, omit = groups[n]
        need(reference in public.PANELS and type(omit) is bool)
        for instance in writers:
            for name, mode, moves in cases(instance, matches[key]):
                for step, (d, y) in zip(public.turns(mode), moves, strict=True):
                    sample = public.SAMPLES[int(not omit)]
                    update(raw[reference, sample, name, mode, step], d, y, verify)
    # The first bucket temporarily holds the omitted cases only.
    for key, row in raw.items():
        reference, sample, name, mode, step = key
        if sample == "all":
            kept = raw[reference, "no_shared_author", name, mode, step]
            for k in public.COLUMNS:
                row[k] += kept[k]
    return raw


def encode(counts):
    buf = StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(public.KEYS + public.COLUMNS)
    for key in public.entries():
        writer.writerow([*key, *(counts[key][k] for k in public.COLUMNS)])
    return buf.getvalue().encode("ascii")


def run(args):
    need(len(args) == 2 and args[0] in ("--record", "--check"))
    create, digest = args[0] == "--record", args[1]
    if create:
        need(not public.REPORT.exists() and not public.LOCK.exists())
    result = document(source.RESULTS, digest)
    details = document(HERE / "changes.json", result["public"]["changes.json"])
    sample = document(HERE / "sampling.json", SAMPLE)["sample"]
    paths = ("SIGNAL.md", "read_signal.py", "joint_signal.py", "test_signal.py")
    pins = {k: sha(read(HERE / k)) for k in paths}
    need(pins["SIGNAL.md"] == PLAN)
    held = document(source.TARGET, result["outcomes"])
    need(held["role"] == "target" and held["independent"] is True)
    frozen = archive.confirmed(held["previous"])
    need(document(source.CHECKED, held["previous"])["decisions"] == result["decisions"])
    _, plan = source.available(frozen["support"])
    need(plan["assignment"] == result["assignment"] and plan["count"] == held["n"])
    matches = source.marked(document(source.labels("target"), held["labels"]), held["n"], "target")
    status = document(source.VIEW.STATUS, plan["positions"])
    need(document(source.VIEW.LOCK, status["lock"])["sample"] == SAMPLE)
    groups = document(source.VIEW.private("groups"), status["data"]["groups"])
    rows = summarize(groups, matches, archive.restore(frozen), verify=not create)
    public.check_table(rows, sample["roles"], details)
    data = encode(rows)
    need(public.parse(data) == rows)
    receipt = dict(results=digest, sampling=SAMPLE, source=pins, table=sha(data))
    put(public.REPORT, data, create)
    print("paired grades", len(rows), put(public.LOCK, pack(receipt), create))


if __name__ == "__main__":
    run(sys.argv[1:])
