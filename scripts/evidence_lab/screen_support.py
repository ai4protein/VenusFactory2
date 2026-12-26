"""Post hoc G4 comparison of all ordered pairs of 2019 query expansions.

Read only the saved topic totals and rule fits. Print the reconstruction with
--print-json, or verify the archived diagnostic by default. No model calls.
"""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import permutations
import json
from math import perm

from . import check_calibration as check

PINS = {
    "cohort.json": "3d4a01246625fbe6eaa5b05bbacb7a3d982fbfc13da3148c9f16f200cfec0ed3",
    "frozen.json": "7fac47e13a18cc843741d81f2e29fc1df7ce6de32dd6c337435edebe25a291bb",
}


def read(base, name):
    path = base / name
    check.require(path.is_file() and not path.is_symlink(), f"Requires existing {name}")
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if name in PINS:
        check.require(sha256(data).hexdigest() == PINS[name], f"Changed input {name}")
    return json.loads(data, object_pairs_hook=check.unique)


def count(gains, pairs):
    """Exact arithmetic. The fitted rule can only tighten the first threshold."""
    check.require(len(gains) >= 3 and pairs, "Need three families and at least one rule pair")
    totals = Counter(opportunities=perm(len(gains), 3) * len(pairs),
                     accept_to_reject=0, rollback_to_reject=0,
                     avoided=Fraction(), missed=Fraction())
    for raw, fitted in pairs:
        check.require(raw[1:] == fitted[1:] and raw[0] <= fitted[0], "Expected gate tightening")
        for i, j in permutations(range(len(gains)), 2):
            x, y = gains[i], gains[j]
            # Preserve the gate tolerance in screening.decision. A decision
            # differs exactly when only the fitted gate rejects the first gain.
            if not raw[0] < 10000 * x - Fraction(1, 10**9) <= fitted[0]:
                continue
            if not check.accepted(raw, x, y):
                totals["rollback_to_reject"] += len(gains) - 2
                continue
            totals["accept_to_reject"] += len(gains) - 2
            for k, z in enumerate(gains):
                if k not in (i, j):
                    totals["avoided"] += max(-z, 0)
                    totals["missed"] += max(z, 0)
    return totals


def metrics(totals):
    n = totals["opportunities"]
    changed = totals["accept_to_reject"]
    relabelled = totals["rollback_to_reject"]
    saved, lost = totals["avoided"], totals["missed"]
    return dict(opportunities=n, action_changes=changed + relabelled,
                rollback_to_reject=relabelled, choice_changes=changed,
                avoided_loss_pp=float(saved * 100 / n),
                missed_gain_pp=float(lost * 100 / n),
                regret_reduction_pp=float((saved - lost) * 100 / n))


def report(base=check.BASE):
    rows = read(base, "cohort.json")["rows"]
    plans = check.plans(read(base, "frozen.json")["fits"])
    families, changes = check.family_changes(rows)
    pairs = [(plans[4, c]["raw"], plans[4, c]["calibrated"]) for c in check.CHAINS]
    directions, pooled = [], Counter()
    for parent, candidate in permutations(check.METHODS, 2):
        gains = [b - a for a, b in zip(changes[parent], changes[candidate], strict=True)]
        totals = count(gains, pairs)
        pooled.update(totals)
        directions.append(dict(parent=parent, candidate=candidate,
                               better=sum(x > 0 for x in gains), worse=sum(x < 0 for x in gains),
                               tied=gains.count(0), **metrics(totals)))
    return dict(scope="Post hoc, repeated use of the 2019 families. No new inference.",
                input_sha256_lf=PINS, generation=4, paths=len(pairs), families=len(families),
                directions=directions, aggregate=metrics(pooled))


def verify(base=check.BASE):
    expected = report(base)
    saved = read(base, "support.json")
    check.require(check.compare(expected, saved, "support") == 0, "Diagnostic differs")
    return expected["aggregate"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-json", action="store_true", help="Print the reconstruction without checking support.json")
    args = parser.parse_args()
    print(json.dumps(report() if args.print_json else verify(), indent=2, sort_keys=True))
