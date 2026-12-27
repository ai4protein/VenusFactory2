"""Scalar, matched successor votes on one realized donor path, without file I/O.

Each call to check starts a fresh history. scores gives the first slot weight 1
and subsequent slots weight 1/3. When combining three paths of a donor, remove
two copies of its common first-slot score, keeping that vote in each history.
"""

from fractions import Fraction as Q

from validate_operator import evaluate


ZERO = Q()


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _offer(row):
    raw = row["offers"]
    if raw is None:
        return None
    _require(type(raw) is list and len(raw) == 4 and all(type(v) is str for v in raw),
             "expected four rational signal strings")
    try:
        return tuple(map(Q, raw))
    except (ZeroDivisionError, ValueError) as exc:
        raise ValueError("invalid rational signal") from exc


def _vote(tree, u, d, observations):
    count = len(observations)
    norm = (abs(u) + d + sum(abs(z) for z, _ in observations)) / (1 + count) or Q(1)

    def scale(x):
        return min(Q(8), max(Q(-8), x / norm))

    def avg(terms):
        return sum(terms, ZERO) / (count or 1)

    history = [(scale(target), choice) for target, choice in observations]
    features = dict(u=scale(u), d=scale(d), n=Q(min(32, count)),
                    avg=avg(z for z, _ in history),
                    mag=avg(abs(z) for z, _ in history),
                    under=avg(z for z, yes in history if not yes and z > 0),
                    over=avg(-z for z, yes in history if yes and z < 0),
                    rate=avg(int(yes) for _, yes in history),
                    last=history[-1][0] if history else ZERO)
    return evaluate(tree, features) > 0


def check(program, rows, reset=False):
    """Return the fixed judge's actions. Do not consult the donor's recorded votes."""
    _require(type(reset) is bool, "reset flag")
    _require(type(program) is dict and set(program) in
             ({"entry", "keep"}, {"entry", "keep", "update"}), "judge schema")
    entries = {True: [], False: []}
    continuations = {(early, trial): [] for early in entries for trial in entries}
    actions = []
    for row in rows:
        offer = _offer(row)
        if offer is None:
            actions.append("F")
            continue
        x, y, b, c = offer
        early = x + y > 0
        d = abs(x - y) / 2
        admit = _vote(program["entry"], (x + y) / 2, d, entries[early])
        kept = _vote(program["keep"], (x + y + b) / 3, d, continuations[early, b > 0])
        actions.append(("A" if kept else "W") if admit else "R")
        if not reset:
            # Keep the forced vote on refusals. Neither vote can use current c.
            entries[early].append(((b + kept * c) / 2, admit))
            continuations[early, b > 0].append((c, kept))
    return actions


def scores(actions, rows, deltas):
    """Weighted sums, not means. D uses the actual donor parent for each offer."""
    totals = dict(regret=ZERO, gain=ZERO, value=ZERO, missed=ZERO, harmful=ZERO)
    for i, (action, row, delta) in enumerate(zip(actions, rows, deltas, strict=True)):
        offer = _offer(row)
        _require(type(action) is str and action in ("F", "R", "W", "A"), "unknown action")
        _require((action == "F") == (offer is None), "delivery mismatch")
        if offer is None:
            continue
        _require(type(delta) in (Q, int), "expected exact value difference")
        weight = Q(1) if i == 0 else Q(1, 3)
        _, _, b, c = offer
        possible = {"R": ZERO, "W": b / 2, "A": (b + c) / 2}
        paid = possible[action]
        totals["regret"] += weight * (max(possible.values()) - paid)
        totals["gain"] += weight * paid
        if action == "A":
            totals["value"] += weight * delta
            totals["harmful"] += weight * max(ZERO, -delta)
        else:
            totals["missed"] += weight * max(ZERO, delta)
    return totals


def self_test():
    def row(x, y, b, c):
        return dict(offers=list(map(str, (x, y, b, c))), action="F", vote=None)

    failed = dict(offers=None)
    fixed = dict(update="step", entry="u", keep="u")
    rows = [row(1, 0, -2, 9), row(0, 0, 2, 3), row(1, 0, 1, -4),
            failed, row(1, 0, 2, 4)]
    actions = check(fixed, rows)
    _require(actions == list("WRAFA"), "strict thresholds and failures")
    deltas = [Q(1), Q(3), Q(-6), ZERO, Q(3, 2)]
    result = scores(actions, rows, deltas)
    _require(result == dict(regret=Q(6), gain=Q(-1, 2), value=Q(-3, 2), missed=Q(2),
                            harmful=Q(2)), "hand-weighted sums")
    _require(all(type(v) is Q for v in result.values()), "exact scores")
    _require(scores(["F", "A"], [failed, rows[4]], [ZERO, Q(3)])["value"] == Q(1),
             "a failed common slot still consumes its first position")

    rule = dict(entry="under", keep=1)
    positive = row(1, 0, -2, 4)
    stream = [positive, failed, row(0, 0, -2, 4), positive]
    _require(check(rule, stream) == list("RFRA"), "forced continuation and sign matching")
    _require(check(rule, stream, reset=True) == list("RFRR"), "reset")
    _require(check(dict(rule, keep=0), stream) == list("RFRR"), "forced withdrawal")
    _require(check(rule, [row(1, 0, -2, -4), positive]) == list("RR"), "audit timing")
    gate = dict(entry=1, keep=["sub", 1, "n"])
    trials = [row(1, 0, 1, 3), row(1, 0, 0, 3), row(1, 0, 1, 3)]
    _require(check(gate, trials) == list("AAW"), "trial sign matching")
    _require(check(gate, trials, reset=True) == list("AAA"), "continuation reset")
    for invalid in (["F"], ["A", "F"], ["?"]):
        try:
            scores(invalid, [positive], [ZERO])
        except ValueError:
            continue
        raise AssertionError("inconsistent action or delivery accepted")


if __name__ == "__main__":
    self_test()
    print("Passed synthetic successor votes and weighted regret/value checks.")
