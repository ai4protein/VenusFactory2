"""Public check of paired delayed and target grades. Does not read documents or run an editor."""
from collections import Counter
import csv
from io import StringIO
from itertools import product
import sys

from archive_client import HERE, document, need, read

ARMS = ("initial", "shared", "paired2", "paired3", "paired4", "paired5", "displaced5", "withheld5", "regret")
PANELS = ("keyword", "title")
SAMPLES = ("all", "no_shared_author")
WAYS = ("J1", "Z1", "J2", "Z2", "active", "authority")
ERRORS = ("optimal", "missed", "harmful_install", "harmful_return", "other")
SIGNALS = ("only", "flat", "joint", "strict", "flag")
KEYS = ("reference", "sample", "selector", "mode", "turn")
REPORT = HERE / "signal.csv"
LOCK = HERE / "signal.lock"
COLUMNS = (
    "n", "target_flat", "target_loss", "delayed_loss", "disjoint", "min_loss", "max_loss",
    *("delayed_" + name for name in ERRORS),
    *(f"{name}_{signal}{end}" for name in ERRORS for signal in SIGNALS for end in ("", "_loss")),
)


def turns(mode):
    return range(1, 5 if mode == "authority" else 6)


def entries():
    for key in product(PANELS, SAMPLES, ARMS, WAYS):
        for t in turns(key[-1]):
            yield (*key, t)


def margin(row, name):
    return sum(row[name + "_" + k] for k in SIGNALS)


def grade(row, tag):
    return sum(row[k + "_" + tag] for k in ERRORS)


def check_one(row):
    n = row["n"]
    need(set(row) == set(COLUMNS) and all(type(v) is int and v >= 0 for v in row.values()) and n > 0)
    need(sum(row["delayed_" + k] for k in ERRORS) == sum(margin(row, k) for k in ERRORS) == n)
    flags = grade(row, "flag")
    only = grade(row, "only")
    need(only == row["optimal_only"] and only <= row["target_flat"] <= margin(row, "optimal"))
    need(flags == n - row["delayed_optimal"] and flags <= row["delayed_loss"] <= 2 * flags)
    need(row["disjoint"] <= n - grade(row, "flat") - only)
    need(row["disjoint"] <= row["min_loss"] <= 16 * row["disjoint"])
    need(row["min_loss"] <= row["max_loss"] <= 16 * (n - row["target_flat"]))
    need(sum(row[k + "_" + g + "_loss"] for k in ERRORS for g in SIGNALS) == row["target_loss"])
    for k, g in product(ERRORS, SIGNALS):
        count = row[k + "_" + g]
        loss = row[k + "_" + g + "_loss"]
        need(loss == 0 if k == "optimal" else count <= loss <= 16 * count)
    # A delayed winner with no tied alternative and positive loss implies disjoint maxima.
    need(grade(row, "strict") - row["optimal_strict"] <= row["disjoint"])
    need(row["disjoint"] <= n - (margin(row, "optimal") - row["optimal_flag"]))


def aggregate(rows, key):
    total = Counter()
    for t in turns(key[-1]):
        total.update(rows[(*key, t)])
    return total


def check_table(rows, roles, detail):
    need(set(rows) == set(entries()))
    same = {}
    for (panel, sample, arm, mode, step), counts in rows.items():
        check_one(counts)
        n = roles[panel]["pairs" if sample == "all" else "retained"]
        need(counts["n"] == 12 * n)
        if sample != "all":
            full = rows[panel, "all", arm, mode, step]
            need(all(v <= full[k] for k, v in counts.items()))
        if mode in ("J1", "Z1", "J2", "Z2"):
            k = panel, sample, step
            common = (counts["target_flat"], counts["disjoint"], counts["min_loss"], counts["max_loss"],
                      grade(counts, "flat"), grade(counts, "only"))
            need(same.setdefault(k, common) == common)
            if step == 1 and mode.startswith("Z"):
                need(counts == rows[panel, sample, arm, "J" + mode[1], step])
    for panel, arm, mode in product(PANELS, ARMS, WAYS):
        r = aggregate(rows, (panel, "all", arm, mode))
        report = detail[panel]["errors"][arm]
        d, a = (report[name + "_" + mode] for name in ("delayed", "target"))
        need(r["n"] == d["turns"] == a["turns"])
        need(r["target_flat"] == a.get("flat", 0))
        need(grade(r, "flat") + grade(r, "only") == d.get("flat", 0))
        need(r["target_loss"] == a["regret"] and r["delayed_loss"] == d["regret"])
        need(all(margin(r, k) == a.get(k, 0) and r["delayed_" + k] == d.get(k, 0) for k in ERRORS))


def parse(data):
    reader = csv.reader(StringIO(data.decode("ascii"), newline=""))
    need(next(reader) == list(KEYS + COLUMNS))
    result = {}
    for key, line in zip(entries(), reader, strict=True):
        need(line[:len(key)] == list(map(str, key)))
        result[key] = dict(zip(COLUMNS, map(int, line[len(key):]), strict=True))
    return result


def verify(pin):
    lock = document(LOCK, pin)
    record = document(HERE / "results.lock", lock["results"])
    detail = document(HERE / "changes.json", record["public"]["changes.json"])
    roles = document(HERE / "sampling.json", lock["sampling"])["sample"]["roles"]
    for name, digest in lock["source"].items():
        need(name in {"SIGNAL.md", "read_signal.py", "joint_signal.py", "test_signal.py"})
        read(HERE / name, digest)
    need(len(lock["source"]) == 4)
    rows = parse(read(REPORT, lock["table"]))
    check_table(rows, roles, detail)
    for panel in PANELS:
        for mode in ("J2", "active"):
            r = aggregate(rows, (panel, "all", "paired5", mode))
            both = grade(r, "flag") - r["optimal_flag"]
            print(panel, mode, "flagged errors", both, "of", r["n"] - margin(r, "optimal"),
                  "disjoint maxima", r["disjoint"], "of", r["n"])
    print("Verified paired grades on", len(rows), "rows")


if __name__ == "__main__":
    need(len(sys.argv) == 2)
    verify(sys.argv[1])
