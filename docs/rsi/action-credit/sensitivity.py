"""Exploratory phase sensitivity of three starting rules on old development data."""
import argparse
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
MATRIX = "238afd37b482a63ba0434004e02967896ceb0a88d5d752a296c4b6a9f5f525de"
PARENTS = ("original", "cautious", "permissive")
RATES = {
    "disagree_R": ("disagree", "R"),
    "terminal_only_R": ("terminal_only", "R"),
    "trial_only_R": ("trial_only", "R"),
    "missed_share": ("missed", "regret"),
    "harmful_share": ("harmful", "regret"),
    "entry_share": ("entry", "regret"),
    "premature_share": ("premature", "regret"),
    "kept_loss_share": ("kept_loss", "regret"),
    "continuation_share": ("continuation", "regret"),
    "feasible_missed_share": ("feasible_missed", "regret"),
    "protected_W": ("protected", "W"),
    "tie_W": ("tie", "W"),
    "missed_benefit_W": ("missed_benefit", "W"),
    "already_losing_W": ("losing", "W"),
    "protected_and_losing_W": ("protected_losing", "W"),
    "tie_and_losing_W": ("tie_losing", "W"),
    "protected_given_losing_W": ("protected_losing", "losing"),
    "tie_given_losing_W": ("tie_losing", "losing"),
}


def assignments():
    indices = range(6)
    for early in combinations(indices, 2):
        remaining = [i for i in indices if i not in early]
        for trial in combinations(remaining, 2):
            yield early + trial + tuple(i for i in remaining if i not in trial)


def components(parent, a1, a2, b1, b2, c1, c2):
    """One integer count or absolute cost per group and offer."""
    a, b, c = a1 + a2, b1 + b2, c1 + c2
    if parent == "original":
        enter, advance = a > 0, a+b > 0
    elif parent == "cautious":
        enter, advance = 2*a > abs(a1-a2), 2*b > abs(b1-b2)
    elif parent == "permissive":
        enter, advance = 2*a + abs(a1-a2) > 0, b > 0
    else:
        raise ValueError("Unknown judge")
    r, w, k = ~enter, enter & ~advance, enter & advance
    forced = b + c*advance
    q = b + np.maximum(c, 0)
    missed = r * np.maximum(0, q)
    harmful = enter * np.maximum(0, -q)
    premature = w * np.maximum(0, c)
    kept_loss = k * np.maximum(0, -c)
    regret = np.maximum(0, np.maximum(b, b+c)) - (w*b + k*(b+c))
    if not np.array_equal(missed + harmful + premature + kept_loss, regret):
        raise ArithmeticError("Regret did not reconstruct")
    return dict(
        R=r, W=w, A=k, disagree=r & ((c > 0) != (forced > 0)),
        terminal_only=r & (c > 0) & (forced <= 0), trial_only=r & (c <= 0) & (forced > 0),
        missed=missed, harmful=harmful, premature=premature, kept_loss=kept_loss,
        entry=missed+harmful, continuation=premature+kept_loss, regret=regret,
        feasible_missed=r*np.maximum(0, forced), protected=w & (c < 0), tie=w & (c == 0),
        missed_benefit=w & (c > 0), losing=w & (b < 0),
        protected_losing=w & (b < 0) & (c < 0), tie_losing=w & (b < 0) & (c == 0))


def deletion_rows(values, sources):
    """First full totals, then every source deletion and every group deletion."""
    array = np.stack(list(values.values()), axis=-1)
    by_group = array.sum(axis=1, dtype=np.int64)
    by_offer = array.sum(axis=0, dtype=np.int64)
    by_source = np.stack([by_offer[indices].sum(axis=0) for indices in sources])
    total = by_group.sum(axis=0)
    if not np.array_equal(total, by_source.sum(axis=0)):
        raise ArithmeticError("Source sums did not reconstruct")
    rows = np.vstack((total, total - by_source, total - by_group))
    return [dict(zip(values, row, strict=True)) for row in rows.tolist()]


def ratio(row, key):
    numerator, denominator = RATES[key]
    return row[numerator] / row[denominator] if row[denominator] else None


def describe(values):
    valid = [v for v in values if v is not None]
    return dict(defined=len(valid), minimum=min(valid) if valid else None,
                median=median(valid) if valid else None, maximum=max(valid) if valid else None)


def summarize(rows, n_sources):
    result = {}
    for key in RATES:
        full = [ratio(row[0], key) for row in rows]
        summary = dict(original_order=full[0], assignments=describe(full))
        for label, selection in (("drop_source", slice(1, n_sources+1)),
                                 ("drop_group", slice(n_sources+1, None))):
            deleted, shifts = [], []
            for base, row in zip(full, rows, strict=True):
                for item in row[selection]:
                    value = ratio(item, key)
                    deleted.append(value)
                    if base is not None and value is not None:
                        shifts.append(abs(base-value))
            summary[label] = dict(**describe(deleted), max_abs_change=max(shifts, default=None))
        result[key] = summary
    return result


def compute():
    sys.path.insert(0, str(HERE.parent / "reset-study"))
    import precision

    _, matrix, _, blocks, _ = precision.archival()
    sources = [s for _, groups in blocks.values() for s in groups]
    if (matrix.shape != (60, 235, 6) or matrix.dtype != np.int64
            or sha256(matrix.astype("<i8").tobytes()).hexdigest() != MATRIX
            or len(sources) != 12 or not all(sources)
            or sorted(i for s in sources for i in s) != list(range(235))):
        raise ValueError("Unexpected historical input")
    report = dict(matrix=MATRIX, assignments=list(map(list, assignments())),
                  source_sizes=list(map(len, sources)), rates=RATES, parents={})
    for parent in PARENTS:
        rows = [deletion_rows(components(parent, *(matrix[..., i] for i in order)), sources)
                for order in assignments()]
        report["parents"][parent] = dict(totals=[r[0] for r in rows],
                                         summary=summarize(rows, len(sources)))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="Save or verify sensitivity.json")
    options = parser.parse_args()
    result = compute()
    if options.save:
        archive = HERE / "sensitivity.json"
        text = json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n"
        if not archive.exists():
            with archive.open("x", encoding="utf8", newline="\n") as f:
                f.write(text)
        if archive.read_text(encoding="utf8") != text:
            raise ValueError("Stored sensitivity result differs")
    for name, panel in result["parents"].items():
        print(name)
        for metric, row in panel["summary"].items():
            stats = row["assignments"]
            print(metric, *(round(x*100, 4) if x is not None else "NA" for x in (
                row["original_order"], stats["minimum"], stats["median"], stats["maximum"],
                row["drop_source"]["max_abs_change"], row["drop_group"]["max_abs_change"])))
