"""Decompose decision losses on the common menu using only public monthly totals."""
import argparse
from collections import Counter
import csv
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path


FIELDS = ("immunology", "plant_biology")
ARMS = ("matched", "ordinary", "displaced", "withheld")
MONTHS = tuple(f"{2024 + i // 12}-{1 + i % 12:02d}" for i in range(30))
BLOCKS = tuple(range(9))
UNIT = 1_000_000
MARGIN = 1_000
MAX_GAP = 980_000
COMPONENTS = ("retain_cost", "install_cost", "return_cost", "remainder")
EVENTS = ("wrong_keep", "harm_install", "harm_return", "miss_install", "miss_return")
ACTIONS = ("keep", "install", "return")
METRICS = ("regret", *ACTIONS, *EVENTS, *("cost_" + name for name in EVENTS))
COLUMNS = ("n", "J", *("J_" + name for name in METRICS))


def require(test, message):
    if not test:
        raise ValueError(message)


def checked(root, name, digest):
    path = root / name
    require(path.is_file() and path.resolve() == path, "Missing or redirected " + name)
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, "Wrong digest for " + name)
    return raw


def account(row, size, oracle):
    """Preserve the full regret and separate the overlap of the two missed actions."""
    require(all(type(row[k]) is int and row[k] >= 0 for k in COLUMNS), "Invalid cell")
    require(row["n"] == size and 0 <= size <= 16, "Different target count")
    require(100 * size <= oracle <= row["J"] <= 980_100 * size, "Invalid cost range")
    require(row["J"] - oracle == row["J_regret"], "Inconsistent oracle loss")
    require(sum(row["J_" + name] for name in ACTIONS) == size, "Action total")
    for name in EVENTS:
        count = row["J_" + name]
        loss = row["J_cost_" + name]
        require(MARGIN * count <= loss <= MAX_GAP * count, "Inconsistent error cost")

    install, back = row["J_miss_install"], row["J_miss_return"]
    wrong = row["J_wrong_keep"]
    both = install + back - wrong
    require(0 <= both <= min(install, back) and wrong <= row["J_keep"], "Invalid overlap")
    harms = row["J_harm_install"], row["J_harm_return"]
    require(harms[0] <= row["J_install"] and harms[1] <= row["J_return"], "Unchosen harm")

    keep_loss = row["J_cost_wrong_keep"]
    missed = row["J_cost_miss_install"], row["J_cost_miss_return"]
    # Where both alternatives are missed, this excess equals the smaller gain.
    excess = sum(missed) - keep_loss
    require(MARGIN * both <= excess <= min(min(missed), MAX_GAP * both), "Double-counted cost")
    first, second = row["J_cost_harm_install"], row["J_cost_harm_return"]
    rest = row["J_regret"] - keep_loss - first - second
    require(rest >= 0, "Accounted cost exceeds regret")
    return dict(
        decisions=size, chosen_loss=row["J"], oracle_loss=oracle, regret=row["J_regret"],
        missed_install_only=wrong - back, missed_return_only=wrong - install, missed_both=both,
        harmful_install=harms[0], harmful_return=harms[1], unique_errors=wrong + sum(harms),
        retain_cost=keep_loss, install_cost=first, return_cost=second, remainder=rest,
    )


def read_months(raw, field):
    source = csv.DictReader(io.StringIO(raw.decode("ascii"), newline=""), strict=True)
    header = source.fieldnames
    required = {"field", "month", "history", "oracle", *COLUMNS}
    require(header and len(header) == len(set(header)) and required <= set(header), "Header")
    by_month = {month: {} for month in MONTHS}
    for row in source:
        require(None not in row and None not in row.values(), "Short or extra field")
        require(row["field"] == field and row["month"] in by_month, "Field or month")
        cells = by_month[row["month"]]
        label = row["history"]
        require(label not in cells, "Repeated record")
        want = ("n", "oracle") if label == "fixed" else COLUMNS
        require(all(row[k].isdigit() for k in want), "Expected a nonnegative integer")
        cells[label] = {k: int(row[k]) for k in want}

    labels = {}
    for generation in range(1, 6):
        for arm in (("shared",) if generation == 1 else ARMS):
            for block in BLOCKS:
                labels[f"alert36-{block:02d}-{arm}-{generation}"] = arm, generation, block
    grid = {}
    for month, cells in by_month.items():
        require(cells.keys() == set(labels) | {"fixed"}, "Incomplete month")
        fixed = cells["fixed"]
        for label, (arm, generation, block) in labels.items():
            grid[arm, generation, block, month] = account(cells[label], fixed["n"], fixed["oracle"])
    sizes = [cells["fixed"]["n"] for cells in by_month.values()]
    require(sum(sizes) >= 230 and sum(n > 0 for n in sizes) >= 24, "Insufficient months")
    return grid


def lookup(grid, arm, generation, block, month):
    return grid["shared" if generation == 1 else arm, generation, block, month]


def omitted(total, size, grouped):
    """Leave out the same group from every term. Empty months are not deletions."""
    means = []
    for subtotal, items in grouped.values():
        if items:
            require(0 < items < size, "Invalid deletion size")
            means.append(Fraction(total - subtotal, (size - items) * UNIT))
    require(means, "No possible deletions")
    return dict(minimum=float(min(means)), maximum=float(max(means)),
                negative=sum(x < 0 for x in means), zero=means.count(0),
                positive=sum(x > 0 for x in means))


def step(grid, generation, control):
    require(generation in range(2, 6) and control in (None, *ARMS[1:]), "Invalid comparison")
    blocks = {b: [0, 0] for b in BLOCKS}
    months = {m: [0, 0] for m in MONTHS}
    changes = Counter()
    size = 0
    terms = [("matched", 1)] if control is None else [("matched", 1), (control, -1)]
    for block in BLOCKS:
        for month in MONTHS:
            net = 0
            n = lookup(grid, "matched", generation, block, month)["decisions"]
            for arm, sign in terms:
                old = lookup(grid, arm, generation - 1, block, month)
                new = lookup(grid, arm, generation, block, month)
                require(old["decisions"] == new["decisions"] == n, "Unpaired sample")
                net += sign * (old["chosen_loss"] - new["chosen_loss"])
                for key in COMPONENTS:
                    changes[key] += sign * (old[key] - new[key])
            size += n
            for group in (blocks[block], months[month]):
                group[0] += net
                group[1] += n
    total = sum(v[0] for v in blocks.values())
    require(size > 0 and total == sum(changes.values()), "Unbalanced components")
    return dict(start=generation - 1, end=generation, control=control, decisions=size,
                gain=total / (size * UNIT),
                contributions={k: changes[k] / (size * UNIT) for k in COMPONENTS},
                omit_block=omitted(total, size, blocks), omit_month=omitted(total, size, months))


def summarize(grid):
    levels = []
    for generation in range(1, 6):
        for arm in (("shared",) if generation == 1 else ARMS):
            sums = Counter()
            for month in MONTHS:
                for block in BLOCKS:
                    sums.update(lookup(grid, arm, generation, block, month))
            levels.append(dict(generation=generation, arm=arm, **sums))
    steps = [step(grid, g, control) for g in range(2, 6) for control in (None, *ARMS[1:])]
    return dict(levels=levels, steps=steps)


def review(root, signature):
    require(root.is_absolute() and root.resolve() == root, "Use an absolute study path")
    stats = json.loads(checked(root, "statistics.lock", signature))
    results = json.loads(checked(root, "outcomes.lock", stats["outcomes"]))
    fields = {}
    for field in FIELDS:
        name = field + "_months.csv"
        raw = checked(root, name, results["statistics"][name])
        fields[field] = summarize(read_months(raw, field))
    return dict(statistics=signature, units=UNIT, fields=fields)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("digest")
    args = parser.parse_args()
    print(json.dumps(review(args.directory, args.digest), sort_keys=True, allow_nan=False))
