"""Independent audit of withdrawal counts for trials with positive first gains.

Inputs are previously computed in-memory credit matrices and retained gates.
This check neither fits a policy nor selects offers using the terminal outcome.
"""
from itertools import product


PATHS = tuple(str(i) for i in range(1, 13))
ARMS = ("adaptive", "fixed", "blind", "mixed")
JUDGES = ("g1", "g2", "g3", "g4", "g5", "blind", "mixed", "fixed")
KEY = ("path", "block", "judge", "donor", "stratum")
VALUES = ("n", "withdrawn", "z", "saved", "helpful", "harmful", "positive", "negative")
UNIT = 1_440_000
BOUNDARY = 2*UNIT*10//36


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _validate(scores):
    _check(type(scores) is dict, "Expected scores")
    n = scores.get("groups")
    _check(type(n) is int and n >= 6, "At least one complete block required")
    unit = scores.get("unit", UNIT)
    _check(type(unit) is int and unit == UNIT, "Incorrect credit scale")
    for name in ("credit", "offered"):
        data = scores.get(name)
        _check(type(data) is dict and set(data) == set(ARMS), f"Incomplete {name} arms")
        for cohort in data.values():
            _check(type(cohort) is dict and set(cohort) == set(PATHS), "Incomplete path set")
            for series in cohort.values():
                _check(type(series) is list and len(series) == 5, "Expected five versions")
                for row in series:
                    _check(type(row) is list and len(row) == n and
                           all(type(x) is int and 0 <= x <= 100*UNIT for x in row),
                           "Invalid credit vector")
    return n//6


def _rules(ledger, path):
    rules = {}
    for judge in JUDGES:
        if judge == "fixed":
            rules[judge] = (50, 0)
            continue
        arm, g = ("adaptive", int(judge[1])) if judge.startswith("g") else (judge, 5)
        try:
            entries = ledger["histories"][f"{path}-{arm}"]
            gate = entries[g-1]["retained"]["gate"]
        except (TypeError, KeyError, IndexError) as error:
            raise ValueError(f"Missing retained gate for path {path}, {judge}") from error
        _check(type(entries) is list and len(entries) == 5 and type(gate) in (list, tuple)
               and len(gate) == 3 and all(type(x) is int and -100 <= x <= 100 for x in gate)
               and gate[1] >= 0, f"Invalid retained gate for path {path}, {judge}")
        # Admission is fixed for this diagnostic. Only continuation can change.
        rules[judge] = gate[1], gate[2]
    return rules


def _index(rows, blocks):
    _check(type(rows) is list, "Expected a list of withdrawal strata")
    indexed = {}
    for row in rows:
        _check(type(row) is dict and row.keys() == set(KEY+VALUES), "Unexpected row fields")
        _check(all(type(row[field]) is int for field in VALUES), "Noninteger row statistic")
        key = tuple(row[k] for k in KEY)
        path, block, judge, donor, band = key
        _check(type(block) is int and 1 <= block <= blocks and path in PATHS and judge in JUDGES
               and donor in ARMS and band in ("low", "high"), "Invalid stratum key")
        _check(key not in indexed, f"Duplicate stratum {key}")
        indexed[key] = tuple(row[k] for k in VALUES)
    return indexed


def _trial_groups(scores, donor, start):
    """Build all paths' candidate changes on the same six groups, in raw units."""
    strata = {"low": [], "high": []}
    for source in PATHS:
        proposals = scores["offered"][donor][source]
        parents = scores["credit"][donor][source]
        for g in range(1, 5):
            x1, x2, y1, y2, z1, z2 = (proposals[g][j]-parents[g-1][j]
                                       for j in range(start, start+6))
            a = x1+x2
            if a > 0:
                # With two observations, twice the MAD is the absolute difference.
                band = "low" if a <= BOUNDARY else "high"
                strata[band].append((source, a, y1+y2, abs(x1-x2), abs(y1-y2), z1+z2))
    return strata


def _recount(opportunities, w, v):
    withdrawn = []
    gains = []
    for _, a, b, da, db, z in opportunities:
        gains.append(z)
        # Multiply both sides of the strict continuation condition by 200.
        if 100*(w*a + (100-w)*b) <= v*(w*da + (100-w)*db):
            withdrawn.append(z)
    return (len(gains), len(withdrawn), sum(gains), -sum(withdrawn),
            sum(z < 0 for z in withdrawn), sum(z > 0 for z in withdrawn),
            sum(z > 0 for z in gains), sum(z < 0 for z in gains))


def verify(scores, ledger, rows):
    """Check all fields, including zero rows, without relying on their order.

    eligible_trials counts an admitted offer once per reviewing path and block.
    checked_decisions additionally counts all eight judges on each such offer.
    """
    blocks = _validate(scores)
    indexed = _index(rows, blocks)
    rules = {p: _rules(ledger, p) for p in PATHS}
    trials = 0
    for block, donor in product(range(1, blocks+1), ARMS):
        bands = _trial_groups(scores, donor, (block-1)*6)
        for path in PATHS:
            for band, cases in bands.items():
                eligible = [case for case in cases if case[0] != path]
                trials += len(eligible)
                for judge, params in rules[path].items():
                    key = path, block, judge, donor, band
                    _check(key in indexed, f"Missing stratum {key}")
                    actual = indexed.pop(key)
                    expected = _recount(eligible, *params)
                    if actual != expected:
                        wrong = [k for k, x, y in zip(VALUES, actual, expected, strict=True) if x != y]
                        raise ValueError(f"Mismatch in {wrong} at {key}")
    _check(not indexed, "Unmatched withdrawal strata")
    return dict(rows=len(rows), paths=len(PATHS), blocks=blocks, judges=len(JUDGES),
                offers_per_path=176, eligible_trials=trials,
                checked_decisions=trials*len(JUDGES))
