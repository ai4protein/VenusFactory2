"""Reconstruct point estimates and changes from the three public monthly tables."""
import csv
import io

from forecast_sums import AVERAGES, STUDY, checked, record
from measures import (CASES, MONTHS, PAIRS, BLOCKS, STEPS, LEVEL, DELTA, GROUPS,
                      measures, validate, require, identifier, divide)


MOVE_NAMES = tuple(f"{a}_to_{b}" for a, b in PAIRS)


def rows(content):
    return csv.DictReader(io.StringIO(content.decode("ascii"), newline=""))


def export(header, records):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    for row in records:
        writer.writerow("" if v is None else f"{v:.12f}" if type(v) is float else v for v in row)
    return buf.getvalue().encode("ascii")


def move_table(sums):
    names = [(m, c) for m in MONTHS for c in CASES]
    require(set(names) == set(sums))
    return export(("month", "history", *MOVE_NAMES), ((m, c, *sums[m, c]) for m, c in names))


def read_moves(raw):
    data = rows(raw)
    require(tuple(data.fieldnames or ()) == ("month", "history", *MOVE_NAMES))
    output = {}
    keys = ((m, c) for m in MONTHS for c in CASES)
    for key, row in zip(keys, data, strict=True):
        require(key == (int(row["month"]), row["history"]))
        output[key] = [int(row[k]) for k in MOVE_NAMES]
    require(move_table(output) == raw, "Noncanonical movement table")
    return output


def indexed(data):
    output = {}
    for row in data:
        key = (int(row["month"]), row["history"])
        require(key not in output, "Duplicate month and history")
        output[key] = row
    return output


def inputs():
    """Bind the baseline and outcome-averaged forecasts to the same assessment."""
    report = record(STUDY/"conditional.lock", AVERAGES)
    primary = record(STUDY/"statistics.lock", report["statistics"])
    observed = checked(STUDY/"cells.csv", primary["files"]["cells.csv"])
    baseline = checked(STUDY/"response_cells.csv", report["files"]["response_cells.csv"])
    required = {(m, c) for m in MONTHS for c in CASES}
    actual = indexed(row for row in rows(observed) if row["month"] != "reduced")
    fixed = {m: actual.pop((m, "fixed")) for m in MONTHS}
    average = indexed(rows(baseline))
    require(set(actual) == set(average) == required)
    sizes = [int(fixed[m]["n"]) for m in MONTHS]
    require(sum(sizes) == 230 and min(sizes) > 0)
    return actual, fixed, average, sizes


def cell_data(raw):
    actual, fixed, average, sizes = inputs()
    output = {}
    for key, distances in read_moves(raw).items():
        m = key[0]
        row, avg = actual[key], average[key]
        require(row["C"] == avg["C"] and row["D"] == avg["D"])
        require(int(row["n"]) == sizes[m] and int(row["C"])-int(row["D"]) == int(row["A"]))
        losses = dict(row, position=avg["position"], uniform=avg["uniform"], prefix=fixed[m]["prefix"])
        vectors = []
        for (start, end), step in zip(PAIRS, distances, strict=True):
            values = (int(losses[start]), int(losses[end]), step)
            validate(sizes[m], *values)
            vectors.append(values)
        output[key] = vectors
    return output, sizes


def levels(cells, sizes):
    result = {}
    for group in GROUPS:
        names = [identifier(group, b) for b in BLOCKS]
        for j, pair in enumerate(PAIRS):
            triples = (cells[m, k][j] for m in MONTHS for k in names)
            sums = tuple(map(sum, zip(*triples, strict=True)))
            result[group, pair] = measures(len(BLOCKS)*sum(sizes), *sums, midpoint=pair[1] == "D")
    return result


def contrasts(scores):
    return {(before, after, pair): divide(scores[before, pair], scores[after, pair])
            for before, after in STEPS for pair in PAIRS}


def estimates(scores, changes):
    return {
        "levels.csv": export(("group", "reference", "alternative", *LEVEL),
                             ((group, *pair, *v) for (group, pair), v in scores.items())),
        "differences.csv": export(("from_group", "to_group", "reference", "alternative", *DELTA),
                                  ((a, b, *pair, *v) for (a, b, pair), v in changes.items())),
    }
