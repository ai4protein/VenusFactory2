"""Scalar audit of all historical development offers, in quarter-billionths.

Only the reconstruction of the integer input matrix is shared. Decisions and
costs are evaluated here with Python integers and exhaustive action payoffs.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys


MATRIX_SHA256 = "238afd37b482a63ba0434004e02967896ceb0a88d5d752a296c4b6a9f5f525de"


def assess(a, b, c):
    """Score a single offer given the sums of the A, B and C pairs."""
    if any(type(value) is not int for value in (a, b, c)):
        raise TypeError("Expected exact integer sums")
    if a <= 0:
        action = "R"
    elif a + b <= 0:
        action = "W"
    else:
        action = "A"

    pay = {"R": 0, "W": b, "A": b + c}
    regret = max(pay.values()) - pay[action]
    wrong = c < 0 if action == "A" else c > 0

    # The best possible trial can still have negative value. Compare refusal
    # with that trial, then charge continuation mistakes only after entry.
    best_trial = max(pay["W"], pay["A"])
    refusal = max(0, best_trial) if action == "R" else 0
    entry = max(0, -best_trial) if action != "R" else 0
    withdrawal = max(0, c) if action == "W" else 0
    retention = max(0, -c) if action == "A" else 0
    if refusal + entry + withdrawal + retention != regret:
        raise ArithmeticError("The four costs do not reconstruct action regret")

    metrics = dict(count=1, terminal_sign=int(wrong), positive_regret=int(regret > 0),
                   terminal_wrong_no_regret=int(wrong and regret == 0),
                   terminal_right_with_regret=int(not wrong and regret > 0),
                   oracle_entry=refusal + entry, continuation=withdrawal + retention,
                   total=regret)
    if action == "R":
        # Force entry but retain the original continuation rule for this check.
        helpful = pay["A" if a + b > 0 else "W"] > 0
        metrics.update(helpful_trial=int(helpful), trial_disagrees=int(helpful != wrong))
    return action, metrics


def compute():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reset-study"))
    import precision

    _, matrix, _, _, _ = precision.archival()
    if matrix.shape != (60, 235, 6) or matrix.dtype.name != "int64":
        raise ValueError("Unexpected historical matrix dimensions or units")
    if sha256(matrix.astype("<i8").tobytes()).hexdigest() != MATRIX_SHA256:
        raise ValueError("Historical matrix content changed")

    table = {action: {} for action in "RWA"}
    for group in matrix.tolist():
        for a1, a2, b1, b2, c1, c2 in group:
            action, row = assess(a1 + a2, b1 + b2, c1 + c2)
            bucket = table[action]
            for field, value in row.items():
                bucket[field] = bucket.get(field, 0) + value
    return table


if __name__ == "__main__":
    print(json.dumps(compute(), indent=2))
