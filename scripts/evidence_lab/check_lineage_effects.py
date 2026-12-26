"""Independent primary-order reconstruction from archived group credits.

There is no model, ranking implementation or resampling dependency here. The
unit of a ranking cell is 1/(36 * 100 * 400) percentage points. Two groups
per period, two charged periods and 176 offers give the supervisor divisor.
"""
from collections import Counter


_PATHS = tuple(str(i) for i in range(1, 13))
_ARMS = ("adaptive", "blind", "fixed", "mixed")
_COMPARATORS = ("blind", "mixed", "fixed")
_REFERENCES = ("leader", "uniform", "history", "first", "local")
_GATES = ("g1", "g2", "g3", "g4", "g5", "blind", "mixed", "fixed")
_JUDGES = (*_GATES, "accept", "reject", "continue")
_STEPS = ((1, 2), (2, 3), (3, 4), (4, 5), (1, 5))
_UNIT = 36 * 100 * 400
_OFFERS = 11 * 4 * 4
_COST = _UNIT * 2 * 2 * _OFFERS


def _check(ok, what):
    if not ok:
        raise ValueError(what)


def _match(actual, expected, name):
    """Exact comparison that distinguishes bools, floats and integers."""
    _check(type(actual) is type(expected), name)
    if type(expected) is dict:
        _check(actual.keys() == expected.keys(), name)
        for k, v in expected.items():
            _match(actual[k], v, f"{name}/{k}")
    elif type(expected) is list:
        _check(len(actual) == len(expected), name)
        for i, v in enumerate(expected):
            _match(actual[i], v, f"{name}/{i}")
    else:
        _check(actual == expected, name)


def _credit(row, n):
    _check(type(row) is list and len(row) == n
           and all(type(x) is int and 0 <= x <= 100*_UNIT for x in row), "Invalid group credits")


def _inputs(data, histories):
    n = data["groups"]
    _check(type(n) is int and 60 <= n <= 100, "Invalid group count")
    _match(data["unit"], _UNIT, "Ranking scale")
    _check(set(histories) == {p+"-"+a for p in _PATHS for a in _ARMS}, "Missing lineage")
    _check(set(data["reference"]) == set(_REFERENCES), "Reference inventory")
    for ref in _REFERENCES:
        _credit(data["reference"][ref], n)
    for p in _PATHS:
        series = [data["common"][p]]
        for v in ("no_memory", "no_withdraw"):
            series.append(data["variants"][v][p])
        for arm in _ARMS:
            history = histories[p+"-"+arm]
            _check(type(history) is list and len(history) == 5, "Expected five decisions")
            series.extend([data["credit"][arm][p], data["offered"][arm][p]])
        for matrix in series:
            _check(type(matrix) is list and len(matrix) == 5, "Expected five checkpoints")
            for row in matrix:
                _credit(row, n)
    return n


def _difference(lhs, rhs):
    return [x-y for x, y in zip(lhs, rhs, strict=True)]


def _ranking(data):
    out = {}
    for p in _PATHS:
        kept = data["credit"]["adaptive"][p]
        sent = data["offered"]["adaptive"][p]
        common = data["common"][p]
        disabled = data["variants"]["no_memory"][p]
        row = {}
        for start, end in _STEPS:
            i, j = start-1, end-1
            gain = _difference(kept[j], kept[i])
            row[f"credit_{start}_{end}"] = gain
            row[f"memory_{start}_{end}"] = _difference(gain, _difference(disabled[j], disabled[i]))
            row[f"generator_{start}_{end}"] = _difference(common[j], common[i])
        row["vs_g3"] = _difference(kept[4], kept[2])
        for ref in _REFERENCES:
            row["vs_"+ref] = _difference(kept[4], data["reference"][ref])
        for v in ("no_memory", "no_withdraw"):
            row["vs_"+v] = _difference(kept[4], data["variants"][v][p][4])
        for arm in _COMPARATORS:
            row["vs_"+arm] = _difference(kept[4], data["credit"][arm][p][4])
            row["proposal_"+arm] = _difference(sent[4], data["offered"][arm][p][4])
        for g in (1, 3):
            row[f"proposal_g{g}"] = _difference(sent[4], sent[g-1])
        for key, values in row.items():
            out.setdefault(key, []).append(values)
    _check(len(out) == 31, "Incomplete ranking reconstruction")
    return out


def _offers(data, histories):
    # The index here is zero based. At index 1 the incumbent is G1, even
    # when the proposed successor was rejected or delivery failed.
    offers = []
    for origin in _PATHS:
        for arm in _ARMS:
            for i in range(1, 5):
                old = data["credit"][arm][origin][i-1]
                new = data["offered"][arm][origin][i]
                event = histories[origin+"-"+arm][i]
                if event.get("error") or ("proposal" in event and event["proposal"] is None):
                    _check(new == old, "Failed offer differs from its parent")
                offers.append((origin, _difference(new, old)))
    _check(len(offers) == 192, "Incomplete logical offer bank")
    return offers


def _specs(histories, p):
    adaptive = histories[p+"-adaptive"]
    specs = {f"g{i+1}": event["retained"]["gate"] for i, event in enumerate(adaptive)}
    for arm in ("blind", "mixed"):
        specs[arm] = histories[p+"-"+arm][4]["retained"]["gate"]
    specs["fixed"] = [0, 50, 0]  # The fixed arm's shadow gate never governs a trial.
    for spec in specs.values():
        _check(type(spec) is list and len(spec) == 3
               and all(type(x) is int and abs(x) <= 100 for x in spec)
               and spec[1] >= 0, "Invalid supervisor")
    return specs


def _decide(spec, a, da, b, db):
    # For two observations, twice the MAD is their absolute difference.
    # Work in these doubled units throughout. Neither test receives C.
    u, w, v = spec
    if 100*a <= u*da:
        return "R"
    score = w*(100*a-v*da) + (100-w)*(100*b-v*db)
    return "A" if score > 0 else "W"


def _assess(histories, offers, sets):
    costs = {judge: {p: [0]*sets for p in _PATHS} for judge in _JUDGES}
    choices = {p: [] for p in _PATHS}
    tallies = {judge: Counter() for judge in _JUDGES}
    # Branch support is counted once per donor and offer, before replicating
    # that offer across the eleven paths allowed to judge it.
    evidence = {a: {k: [] for k in ("-1", "0", "1")} for a in "RAW"}
    gates = {p: _specs(histories, p) for p in _PATHS}
    for index in range(sets):
        start = 6*index
        rows = {p: [] for p in _PATHS}
        for donor, values in offers:
            a1, a2, b1, b2, c1, c2 = values[start:start+6]
            a, b, c = a1+a2, b1+b2, c1+c2
            da, db = abs(a1-a2), abs(b1-b2)
            earned = {"R": 0, "W": b, "A": b+c}
            best = max(earned.values())
            fixed = "R" if a <= 0 else ("A" if a+b > 0 else "W")
            alternative = {"R": b+c if a+b > 0 else b, "W": b+c, "A": b}[fixed]
            gain = alternative - earned[fixed]
            evidence[fixed][str((gain > 0)-(gain < 0))].append((donor, index))
            for p in _PATHS:
                if p == donor:
                    continue
                actions = {k: _decide(spec, a, da, b, db) for k, spec in gates[p].items()}
                _check(actions["fixed"] == fixed, "Fixed action")
                rows[p].append(actions["g5"])
                actions["accept"], actions["reject"] = "A", "R"
                actions["continue"] = "A" if actions["g5"] == "W" else actions["g5"]
                for judge, act in actions.items():
                    loss = best - earned[act]
                    costs[judge][p][index] += loss
                    stats = tallies[judge]
                    stats[act] += 1
                    stats["positive_regret"] += loss != 0
                    stats["terminal_error"] += c < 0 if act == "A" else c > 0
                    stats["changed_"+fixed] += act != fixed
                    if act == "W":
                        stats["helped"] += c < 0
                        stats["tied"] += c == 0
                        stats["harmed"] += c > 0
        for p, row in rows.items():
            _check(len(row) == _OFFERS, "Incorrect other-path offer count")
            choices[p].append("".join(row))
    branches = {}
    eligible = True
    for branch, bins in evidence.items():
        branches[branch] = {}
        for sign, cases in bins.items():
            n_paths = len({p for p, _ in cases})
            n_sets = len({j for _, j in cases})
            branches[branch][sign] = dict(n=len(cases), paths=n_paths, sets=n_sets)
            if sign != "0" and (n_paths < 8 or n_sets < 4):
                eligible = False
    return dict(regret=costs, choices=choices, actions={k: dict(v) for k, v in tallies.items()},
                support=dict(eligible=eligible, branches=branches),
                verified=sets*12*_OFFERS*len(_GATES))


def _supervisors(costs):
    pairs = {f"{i}_{j}": (f"g{i}", f"g{j}") for i, j in _STEPS}
    for other in ("fixed", "accept", "reject", "blind", "mixed", "continue"):
        pairs[other] = (other, "g5")
    return {"supervisor_"+label: [_difference(costs[left][p], costs[right][p]) for p in _PATHS]
            for label, (left, right) in pairs.items()}


def verify(ranking, supervision, ledger, ranking_contrasts, supervision_contrasts):
    """Verify an entire year of integer contrast matrices in recorded order."""
    try:
        histories = ledger["histories"]
        n = _inputs(ranking, histories)
        sets, unused = divmod(n, 6)
        _match(supervision["unit"], _COST, "Supervisor scale")
        _match(supervision["sets"], sets, "Set count")
        _match(supervision["unused"], unused, "Incomplete tail")
        _match(ranking_contrasts, _ranking(ranking), "Ranking contrasts")
        offers = _offers(ranking, histories)
        results = _assess(histories, offers, sets)
        for field, expected in results.items():
            if field in ("regret", "choices") or field in supervision:
                _match(supervision[field], expected, "Supervisor "+field)
        _match(supervision_contrasts, _supervisors(results["regret"]), "Supervisor contrasts")
    except (TypeError, KeyError, AttributeError, IndexError) as exc:
        raise ValueError("Malformed lineage tables") from exc
    return dict(ranking_contrasts=31, supervision_contrasts=11, groups=n, sets=sets, unused=unused,
                offers=len(offers), offers_per_path=_OFFERS, supervision_decisions=12*sets*_OFFERS*11,
                regret_cells=12*sets*11, ranking_cells=31*12*n, supervision_cells=11*12*sets)
