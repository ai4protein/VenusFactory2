"""Independent, in-memory sibling replay. No policy, model or file imports.

Generation lists start at G1. Effects use unscaled integer credit, in packet
order H,H,A,A,B,B,C,C. A mirror negates all seven inputs of an archive row
and rescores both programs. It never changes the actual installation.
"""
from numbers import Integral


_ARMS = ("true", "sham", "local")
_PATHS = tuple(range(1, 13))
_ARCHIVES = (2, 3, 4, 2, 3)
_START = {"trial": [20, 1, 0, 0, 0, 0], "keep": [20, 1, 1, 0, 0, 0, 0]}
_FIELDS = ("parent", "proposal", "retained", "action", "diff", "slot")


def _require(test, message):
    if not test:
        raise ValueError(message)


def _program(rule):
    _require(type(rule) is dict and set(rule) == {"trial", "keep"}, "program keys")
    for key, width in (("trial", 6), ("keep", 7)):
        terms = rule[key]
        _require(type(terms) is list and len(terms) == width and
                 all(type(x) is int and -100 <= x <= 100 for x in terms), key)
    _require(all(x >= 0 for x in rule["trial"][-2:]), "negative option")


def _row(values):
    _require(len(values) == 7 and all(
        isinstance(x, Integral) and not isinstance(x, bool) and abs(int(x)) <= 10**12
        for x in values), "seven bounded integer observations required")
    return tuple(map(int, values))


def _decide(rule, row):
    # Native integers. Each interaction is gated by a strict sign test.
    h, a1, a2, b1, b2, _, _ = row
    a = (a1 + a2) * 20
    b = (b1 + b2) * 20
    s, t, u, v, w, q = rule["trial"]
    entry = h * (s + (u if h*a < 0 else 0)) + a * (t + (v if a1*a2 > 0 else 0))
    entry += abs(20*a1 - 20*a2)*w + abs(a-h)*q
    if entry <= 0:
        return 0
    r, s, t, u, v, w, q = rule["keep"]
    stick = h * (r + (u if h*(a+b) < 0 else 0))
    stick += a * (s + (v if a1*a2 > 0 else 0))
    stick += b * (t + (w if b1*b2 > 0 else 0))
    if a*b > 0:
        stick += q*(a+b)
    return 2 if stick > 0 else 1


def act(rule, row):
    """Evaluate a single seven-integer observation. R=0, W=1, A=2."""
    _program(rule)
    return _decide(rule, _row(row))


def _inputs(development, failures):
    _require(set(development) == set(_PATHS) and all(type(p) is int for p in development),
             "development paths")
    masks = {}
    for g in sorted(set(_ARCHIVES)):
        values = failures(g)
        if hasattr(values, "tolist"):
            values = values.tolist()
        _require(len(values) == 48 and all(type(x) is bool for x in values),
                 "archive failure mask")
        masks[g] = tuple(values)
    data = {}
    for p in _PATHS:
        _require(len(development[p]) == 5, "generation count")
        for g, (matrix, source) in enumerate(zip(development[p], _ARCHIVES), 1):
            _require(getattr(matrix, "shape", None) == (8, 48, 7)
                     and str(matrix.dtype) == "int64", "development matrix")
            flat = []
            for packet in matrix.tolist():
                for failed, values in zip(masks[source], packet, strict=True):
                    row = _row(values)
                    if failed:
                        _require(not any(row), f"failed archive changed credit p{p} g{g}")
                    flat.append(row)
            data[p, g] = (flat, [tuple(-x for x in row) for row in flat])
    return data, [sum(masks[k]) for k in _ARCHIVES]


def _effect(parent, offer, rows):
    diff = [0]*8
    changed = won = lost = 0
    for index, row in enumerate(rows):
        old = _decide(parent, row)
        new = _decide(offer, row)
        if old == new:
            continue
        changed += 1
        b = row[3]+row[4]
        pay = (0, b, b+row[5]+row[6])
        delta = pay[new]-pay[old]
        diff[index//48] += delta
        won += delta > 0
        lost += delta < 0
    return dict(diff=diff, changed=changed, won=won, lost=lost)


def _event(event, parent, context, g, panels):
    _require(type(event) is dict and all(k in event for k in _FIELDS), context+" fields")
    _program(event["parent"])
    _program(event["retained"])
    _require(parent == event["parent"], context+" wrong parent")
    proposal = event["proposal"]
    if proposal is not None:
        _program(proposal)
    offer = parent if proposal is None else proposal
    raw, mirror = (_effect(parent, offer, rows) for rows in panels)
    expected, result, retained = [0]*8, "failed", parent
    if proposal is not None:
        if g == 1:
            result, retained = "initial", proposal
        else:
            expected = raw["diff"]
            history = 20*(expected[0]+expected[1])
            result = "RWA"[act(parent, [history, *expected[2:]])]
            if result == "A":
                retained = proposal
    diff = event["diff"]
    _require(type(diff) is list and all(type(x) is int for x in diff)
             and diff == expected, context+" packet gains")
    _require(event["action"] == result, context+" installation decision")
    _require(event["retained"] == retained, context+" installed program")
    return dict(original=raw, mirror=mirror)


def _summarize(items, initial):
    totals = {x: 0 for x in ("initial", "failed", "R", "W", "A")}
    for event, _ in items:
        totals[event["action"]] += 1
    summary = dict(actions=totals, retained_changes=sum(
        event["parent"] != event["retained"] for event, _ in items))
    for direction in ("original", "mirror"):
        offers = [(e["action"], effect[direction]) for e, effect in items
                  if e["proposal"] is not None]
        d = [sum(x["diff"][j] for _, x in offers) for j in range(8)]
        signs = {k: [0, 0, 0] for k in ("initial", "R", "W", "A")}
        installed = 0
        for action, x in offers:
            delta = x["diff"]
            b, c = sum(delta[4:6]), sum(delta[6:])
            signs[action][0 if c > 0 else 1 if c == 0 else 2] += 1
            if action in ("A", "W"):
                installed += b + (c if action == "A" else 0)
        summary[direction] = dict(
            diff=d, terminal_positive_tie_negative=signs,
            upgrade_payoff=None if initial else installed,
            **{key: sum(x[key] for _, x in offers) for key in ("changed", "won", "lost")})
    return summary


def _fork(pairs, matrices):
    """Separate nominal inheritance from actual use on both sides of a fork."""
    result = dict(shared_slot=0, different_parent=0, parent_action_differs=0,
                  different_parent_both_delivered=0, different_parent_distinct_children=0,
                  different_parent_child_actions_differ=0, different_retained=0)
    for (a, b), rows in zip(pairs, matrices, strict=True):
        result["shared_slot"] += a["slot"] == b["slot"]
        result["different_retained"] += a["retained"] != b["retained"]
        if a["parent"] == b["parent"]:
            continue
        result["different_parent"] += 1
        result["parent_action_differs"] += any(
            _decide(a["parent"], x) != _decide(b["parent"], x) for x in rows)
        if a["proposal"] is None or b["proposal"] is None:
            continue
        result["different_parent_both_delivered"] += 1
        result["different_parent_distinct_children"] += a["proposal"] != b["proposal"]
        result["different_parent_child_actions_differ"] += any(
            _decide(a["proposal"], x) != _decide(b["proposal"], x) for x in rows)
    return result


def audit(ledger, development, failures):
    """Verify all 180 logical events without reading receipts or prompting.

    First-generation effects compare the initial rule to POOLED descriptively.
    Failed submissions have zero effects and are excluded from terminal signs.
    Mirror upgrade_payoff holds the actual installation decision fixed. Fork
    counts refer to paths, with action differences measured on original rows.
    """
    data, archives = _inputs(development, failures)
    histories = ledger["histories"]
    keys = [f"{p}-{arm}" for p in _PATHS for arm in _ARMS]
    _require(set(histories) == set(keys) and all(len(histories[k]) == 5 for k in keys),
             "logical histories")
    effects = {k: [] for k in keys}
    by_arm = {arm: [] for arm in _ARMS}
    forks = {name: [] for name in ("true-sham", "true-local", "sham-local")}
    physical, failed_slots = [], []
    for g in range(1, 6):
        slots = {}
        for p in _PATHS:
            prefix = f"g{g}-p{p:02}-"
            for arm in _ARMS:
                k = f"{p}-{arm}"
                event = histories[k][g-1]
                lineage = f"{p}-true" if arm == "local" else k
                parent = _START if g == 1 else histories[lineage][g-2]["retained"]
                effects[k].append(_event(event, parent, f"{k} g{g}", g, data[p, g]))
                slot = event["slot"]
                _require(slot in [prefix+s for s in _ARMS], "invalid slot")
                owner = histories[f"{p}-{slot[len(prefix):]}"][g-1]
                _require(all(event[key] == owner.get(key) for key in _FIELDS),
                         "inconsistent shared delivery")
                slots[slot] = event
            if g == 1:
                _require(len({histories[f"{p}-{a}"][0]["slot"] for a in _ARMS}) == 1,
                         "initial submission not shared")
        physical.append(len(slots))
        failed_slots.append(sum(e["proposal"] is None for e in slots.values()))
        for arm in _ARMS:
            items = [(histories[k][g-1], effects[k][g-1]) for k in keys
                     if k.endswith("-"+arm)]
            by_arm[arm].append(_summarize(items, g == 1))
        for label in forks:
            left, right = label.split("-")
            pairs = [(histories[f"{p}-{left}"][g-1], histories[f"{p}-{right}"][g-1])
                     for p in _PATHS]
            forks[label].append(_fork(pairs, [data[p, g][0] for p in _PATHS]))
    return dict(generations=list(range(1, 6)), logical=[len(keys)]*5,
                physical=physical, failed_slots=failed_slots,
                archives=dict(generation=list(_ARCHIVES), failed_of_48=archives),
                by_arm=by_arm, effects=effects, forks=forks)
