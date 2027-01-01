"""Read the descriptive comparison from released counts and checked writer averages."""
import csv
from io import StringIO
from itertools import combinations, product
from statistics import fmean
import sys

from archive_client import HERE, document, need, read

LOCK = HERE / "exchanges.lock"
PANELS = ("keyword", "title")
SAMPLES = ("all", "no_shared_author")
ORDER = ("shared", "paired2", "paired3", "paired4", "paired5")
PAIRS = tuple(combinations(ORDER, 2))
LISTS = ("D1", "D2", "N", "frozen")
CLASSES = ("single_plain", "single_marked", "repeated_plain", "repeated_marked")
COLUMNS = ("left_only", "lost_hits", "right_only", "added_hits", "common", "shared_hits")
NAMES = ("D1", "D2", "J2", "N", "frozen", "N_minus_frozen")
EXCHANGES = "list_exchanges.csv"
CHANGES = "between_edits.csv"
FILES = ("EXCHANGES.md", "read_exchanges.py", "list_exchanges.py", "test_exchanges.py")


def contrasts():
    for first, second in PAIRS:
        for field in LISTS:
            yield first, second, field
    for first in ORDER:
        for field in ("D2", "N"):
            yield first, "quadratic", field


def encode(columns, rows):
    buffer = StringIO(newline="")
    out = csv.writer(buffer, lineterminator="\n")
    out.writerow(columns)
    for row in rows:
        need(len(row) == len(columns))
        out.writerow(row)
    return buffer.getvalue().encode("ascii")


def key_rows():
    for endpoint, sample in product(PANELS, SAMPLES):
        for pair in contrasts():
            yield endpoint, sample, *pair


def render(table):
    records = []
    for key in key_rows():
        for shape, values in zip(CLASSES, table[key], strict=True):
            records.append([*key, shape, *values])
    need(len(table) == 200 and len(records) == 800)
    return encode(("reference", "sample", "left", "right", "ranking", "word_group", *COLUMNS), records)


def read_table(data):
    reader = csv.reader(StringIO(data.decode("ascii"), newline=""))
    need(next(reader) == ["reference", "sample", "left", "right", "ranking", "word_group", *COLUMNS])
    table = {}
    for key in key_rows():
        table[key] = []
        for cls in CLASSES:
            row = next(reader, [])
            need(row[:6] == [*key, cls] and len(row) == 12)
            table[key].append(tuple(map(int, row[6:])))
    need(next(reader, None) is None and data == render(table))
    return table


def pair_values(means, left, right, key):
    def get(arm):
        if arm == "quadratic":
            return means[left]["quadratic"]
        if key == "N_minus_frozen":
            return means[arm]["N"] - means[arm]["frozen"]
        return means[arm][key]
    return get(left), get(right)


def check_counts(counts, expected):
    need(len(counts) == 4)
    for row in counts:
        need(len(row) == 6 and all(type(v) is int and v >= 0 for v in row))
        need(all(h <= n for n, h in zip(row[::2], row[1::2], strict=True)))
    lost, out, added, gain, retained, kept = [sum(column) for column in zip(*counts, strict=True)]
    need(lost == added and lost + retained == expected and expected > 0)
    return (out + kept) / expected, (gain + kept) / expected


def inspect(table, primary, roles):
    signatures = {}
    for key in key_rows():
        ref, sample, left, right, ranking = key
        means = primary[ref]["means"][sample]
        groups = roles[ref]["journals" if sample == "all" else "retained_journals"]
        n = 60 * groups * 12 * 16
        observed = check_counts(table[key], n)
        expected = pair_values(means, left, right, ranking)
        need(all(abs(x - y) < 1e-13 for x, y in zip(observed, expected, strict=True)))
        for arm, offset, field in ((left, 0, ranking), (right, 2, "quadratic" if right == "quadratic" else ranking)):
            name = (ref, sample, arm, field)
            margin = [(z[offset] + z[4], z[offset+1] + z[5]) for z in table[key]]
            need(signatures.setdefault(name, margin) == margin)
    need(len(signatures) == 84)


def differences(info, assignments):
    masks = {}
    for item in assignments["pairs"]:
        if item["edit"] == 1:
            k = item["left"], item["right"], item["block"]
            need(k not in masks and type(item["same_request"]) is bool)
            masks[k] = item["same_request"]
    need(len(masks) == 432)
    rows = []
    for ref in PANELS:
        data = info[ref]
        for a, b in PAIRS:
            same = [masks[a, b, i] for i in range(12)]
            for column in NAMES:
                def delta(averages):
                    before, after = pair_values(averages, a, b, column)
                    return after - before
                group, reduced = (delta(data["means"][sample]) for sample in SAMPLES)
                changes = [delta(writer) for writer in data["writers"]]
                need(len(changes) == 12 and abs(fmean(changes) - group) < 1e-13)
                more = sum(x > 1e-13 for x in changes)
                less = sum(x < -1e-13 for x in changes)
                def average(flag):
                    part = [v for v, match in zip(changes, same, strict=True) if match == flag]
                    return fmean(part) if part else None
                rows.append([ref, a, b, column, group, reduced, more, 12-more-less, less,
                             sum(same), average(True), average(False), *changes])
    need(len(rows) == 120)
    fields = ("reference", "left", "right", "metric", "difference", "omitting_shared_authors", "higher",
              "tied", "lower", "identical_first", "mean_identical", "mean_different",
              *("block_" + str(i) for i in range(12)))
    return encode(fields, rows)


def inputs(result_pin, sampling_pin):
    seal = document(HERE / "results.lock", result_pin)
    measures = document(HERE / "changes.json", seal["public"]["changes.json"])
    decisions = document(HERE / "assignments.json", seal["assignment"])
    sample = document(HERE / "sampling.json", sampling_pin)["sample"]
    return seal, measures, decisions, sample["roles"]


def verify(pin):
    seal = document(LOCK, pin)
    need(set(seal["sources"]) == set(FILES) and set(seal["tables"]) == {EXCHANGES, CHANGES})
    for name, sig in seal["sources"].items():
        read(HERE / name, sig)
    _, measures, decisions, roles = inputs(seal["results"], seal["sample"])
    need(read(HERE / CHANGES, seal["tables"][CHANGES]) == differences(measures, decisions))
    table = read_table(read(HERE / EXCHANGES, seal["tables"][EXCHANGES]))
    inspect(table, measures, roles)
    print("Verified 800 exchange rows and 120 descriptive comparisons of submitted and active rankings")


if __name__ == "__main__":
    need(len(sys.argv) == 2)
    verify(sys.argv[1])
