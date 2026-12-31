"""Public verification of the supplementary history decomposition. Standard library only."""
from collections import Counter
import csv
from fractions import Fraction
from io import StringIO
from itertools import product
import sys

from archive_client import HERE, document, need, read
import read_signal as signal
from read_signal import ARMS, ERRORS, PANELS, SAMPLES

KEYS = ("reference", "sample", "selector", "edit")
SETTINGS = ("Z", "C", "M", "P", "U", "J")
ROUTES = ("history", "count", "state", "differences", "earlier", "update", "interaction")
BLOCKS = tuple(range(12))
STEPS = tuple(range(1, 6))
CASES = tuple(product(PANELS, SAMPLES, ARMS, (1, 2)))
EXTRA = "paired5_minus_shared"
ACTS = ("keep", "install", "return")
FREQUENCIES = (
    "n", "install_legal", "return_legal", "changed", "better", "worse", "tied", "repaired", "introduced",
    "M_hits", "J_hits", *(f"{mode}_{key}" for mode in ("M", "J") for key in (*ACTS, *ERRORS)),
    *(f"{i}_to_{j}" for i, j in product(ERRORS, repeat=2)),
    *("changed_from_M_" + k for k in SETTINGS),
)
VALUES = ("denominator", *("units_" + k for k in SETTINGS), *SETTINGS, *ROUTES)
TABLE = "information_effects.csv"
COUNTS = "information_transitions.csv"
LOCK = HERE / "information_results.lock"


def portions(totals, den):
    """All differences are computed with rational arithmetic before conversion for display."""
    need(len(totals) == 6 and type(den) is int and den > 0)
    z, c, m, p, u, j = values = [Fraction(x, den) for x in totals]
    earlier = (p - m + j - u) / 2
    update = (u - m + j - p) / 2
    interaction = j - p - u + m
    parts = j - z, c - z, m - c, j - m, earlier, update, interaction
    need(j - m == earlier + update and sum(parts[1:4]) == parts[0])
    need(earlier == p - m + interaction / 2 and update == u - m + interaction / 2)
    return [den, *totals, *map(float, (*values, *parts))]


def summary(numbers):
    """Report block differences, the mean and the contrast for the two designated selectors."""
    result = {}
    for ref, sample, selector, edit in product(PANELS, SAMPLES, (*ARMS, EXTRA), (1, 2)):
        key = ref, sample, selector, edit
        base = []
        for block in BLOCKS:
            if selector == EXTRA:
                u, v = [numbers[ref, sample, name, edit, block] for name in ("paired5", "shared")]
                need(u[0] == v[0])
                raw = [u[0], *(a - b for a, b in zip(u[1:], v[1:], strict=True))]
            else:
                raw = numbers[(*key, block)]
                need(all(0 <= n <= raw[0] for n in raw[1:]))
            base.append(raw)
        need(len({v[0] for v in base}) == 1)
        base.append([sum(v) for v in zip(*base, strict=True)])
        for label, cell in zip((*BLOCKS, "mean"), base, strict=True):
            result[(*key, label)] = dict(zip(VALUES, portions(cell[1:], cell[0]), strict=True))
    need(len(numbers) == 12 * len(CASES))
    return result


def encode(labels, fields, data):
    out = StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow([*labels, *fields])
    for coords, row in data.items():
        need(len(coords) == len(labels) and row.keys() == set(fields))
        writer.writerow([*coords, *(row[k] for k in fields)])
    return out.getvalue().encode("ascii")


def effects(table):
    return encode((*KEYS, "block"), VALUES, table)


def counts(table):
    return encode((*KEYS, "turn"), FREQUENCIES, table)


def decode(data, headers, labels, fields, numeric):
    reader = csv.reader(StringIO(data.decode("ascii"), newline=""))
    need(next(reader) == [*headers, *fields])
    result = {}
    for key, row in zip(labels, reader, strict=True):
        need(row[:len(key)] == list(map(str, key)) and len(row) == len(key) + len(fields))
        values = list(map(int, row[len(key):len(key) + numeric]))
        values.extend(map(float, row[len(key) + numeric:]))
        result[key] = dict(zip(fields, values, strict=True))
    return result


def inspect_effects(data, roles, primary):
    order = product(PANELS, SAMPLES, (*ARMS, EXTRA), (1, 2), (*BLOCKS, "mean"))
    tab = decode(data, (*KEYS, "block"), order, VALUES, 7)
    units = {}
    for panel, sample, arm, edit in CASES:
        full = sample == "all"
        journals = roles[panel]["journals" if full else "retained_journals"]
        for block in (*BLOCKS, "mean"):
            key = panel, sample, arm, edit, block
            row = tab[key]
            den = journals * 60 * 80
            report = primary[panel]
            if block == "mean":
                den *= 12
                match = report["means"][sample][arm]
            else:
                units[key] = [row[k] for k in VALUES[:7]]
                match = report["writers"][block][arm] if full else None
            need(row["denominator"] == den)
            if match is not None:
                for name in ("Z", "J"):
                    need(row[name] == match[name + str(edit)])
                need(abs(row["history"] - match["L" + str(edit)]) < 1e-13)
            need(abs(row["J"] - row["Z"] - row["count"] - row["state"] -
                     row["earlier"] - row["update"]) < 1e-13)
            need(abs(row["differences"] - row["earlier"] - row["update"]) < 1e-13)
    need(effects(summary(units)) == data)
    return tab


def validate_turn(row, count, turn):
    need(set(row) == set(FREQUENCIES))
    need(all(type(k) is int and k >= 0 for k in row.values()))
    need(row["n"] == row["install_legal"] == count > 0 and row["return_legal"] <= count)
    need(row["better"] + row["worse"] + row["tied"] == count)
    need(row["better"] + row["worse"] <= row["changed"] <= count)
    need(row["repaired"] <= row["better"] and row["introduced"] <= row["worse"])
    need(row["changed_from_M_M"] == 0 and row["changed_from_M_J"] == row["changed"])
    need(all(row["changed_from_M_" + k] <= (0 if turn == 1 else count) for k in SETTINGS))
    for mode in ("M", "J"):
        need(sum(row[mode + "_" + k] for k in ACTS) == count)
        need(sum(row[mode + "_" + k] for k in ERRORS) == count)
        need(row[mode + "_hits"] <= 16 * count and row[mode + "_return"] <= row["return_legal"])
        for action, error in zip(ACTS, ERRORS[1:4], strict=True):
            need(row[mode + "_" + error] <= row[mode + "_" + action])
    for key in ERRORS:
        need(sum(row[key + "_to_" + j] for j in ERRORS) == row["M_" + key])
        need(sum(row[i + "_to_" + key] for i in ERRORS) == row["J_" + key])
    need(row["repaired"] == row["J_optimal"] - row["optimal_to_optimal"])
    need(row["introduced"] == row["M_optimal"] - row["optimal_to_optimal"])
    same = sum(row[k + "_to_" + k] for k in ERRORS)
    need(count - same <= row["changed"])
    delta = row["J_hits"] - row["M_hits"]
    need(row["better"] - 16 * row["worse"] <= delta <= 16 * row["better"] - row["worse"])


def inspect_counts(data, roles, primary, grades, frozen):
    labels = ((*k, turn) for k in CASES for turn in STEPS)
    tab = decode(data, (*KEYS, "turn"), labels, FREQUENCIES, len(FREQUENCIES))
    common = {}
    changes = [0] * 6
    for panel, sample, arm, edit in CASES:
        block = Counter()
        full = sample == "all"
        n = roles[panel]["pairs" if full else "retained"]
        for t in STEPS:
            r = tab[panel, sample, arm, edit, t]
            validate_turn(r, 12 * n, t)
            y = grades[panel, sample, arm, "J" + str(edit), t]
            need(all(r["J_" + k] == signal.margin(y, k) for k in ERRORS))
            key = panel, sample, t
            need(common.setdefault(key, r["return_legal"]) == r["return_legal"])
            if full:
                for j, mode in enumerate(SETTINGS):
                    changes[j] += r["changed_from_M_" + mode]
                block.update(r)
            else:
                need(all(v <= tab[panel, "all", arm, edit, t][k] for k, v in r.items()))
        if full:
            reported = primary[panel]["errors"][arm]["target_J" + str(edit)]
            need(block["n"] == reported["turns"] and block["J_hits"] == reported["chosen_hits"])
            need(block["return_legal"] == reported["returns_available"])
            need(all(block["J_" + k] == reported.get(k, 0) for k in (*ACTS, *ERRORS)))
    need(changes == frozen["different_from_M"] and counts(tab) == data)
    return tab


def inspect_tables(tables, frozen, roles, primary, grades):
    need(set(tables) == {TABLE, COUNTS})
    effects_table = inspect_effects(tables[TABLE], roles, primary)
    inspect_counts(tables[COUNTS], roles, primary, grades, frozen)
    return effects_table


def inputs(pin):
    pairs = document(signal.LOCK, pin)
    result = document(HERE / "results.lock", pairs["results"])
    roles = document(HERE / "sampling.json", pairs["sampling"])["sample"]["roles"]
    primary = document(HERE / "changes.json", result["public"]["changes.json"])
    grades = signal.parse(read(signal.REPORT, pairs["table"]))
    signal.check_table(grades, roles, primary)
    return pairs, result, roles, primary, grades


def history(pin):
    check = document(HERE / "information_verified.lock", pin)
    first = document(HERE / "information.lock", check["record"])
    need(check["independent"] is True and all(first[k] == check[k] for k in ("choices", "confirmed", "private")))
    require = ("INFORMATION.md", "replay_information.py", "read_information.py",
               "score_information.py", "test_information.py")
    need(set(first["files"]) == set(require))
    for k in require:
        read(HERE / k, first["files"][k])
    need(first["settings"] == list(SETTINGS) and first["selectors"] == list(ARMS))
    return first


def verify(pin):
    record = document(LOCK, pin)
    first = history(record["verified"])
    pairs, result, roles, primary, grades = inputs(record["grades"])
    target = document(HERE / "target.lock", result["outcomes"])
    need(target["previous"] == first["confirmed"] and pairs["results"] == record["results"])
    need(document(HERE / "confirmed.lock", first["confirmed"])["decisions"] == result["decisions"])
    n = sum(roles[k]["pairs"] for k in PANELS)
    need(first["dimensions"] == [n, 12, 9, 2, 6, 5] and first["choices"] == n * 6480 and n == first["n"])
    need(set(record["public"]) == {TABLE, COUNTS})
    data = {name: read(HERE / name, digest) for name, digest in record["public"].items()}
    checked = inspect_tables(data, first, roles, primary, grades)
    for panel in PANELS:
        row = checked[panel, "all", EXTRA, 2, "mean"]
        print(panel, "G5 minus G1 at edit two", {k: round(100 * row[k], 6) for k in ROUTES})
    print("Verified", len(checked), "rows of weighted results and", len(CASES) * 5, "transition rows")


if __name__ == "__main__":
    need(len(sys.argv) == 2)
    verify(sys.argv[1])
