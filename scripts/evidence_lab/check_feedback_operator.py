"""Numerical replay from ordered observations. No study files or policy imports."""
from collections import Counter, defaultdict
from hashlib import sha256
import json


BRANCHES = ("reject", "accept", "rollback")
METHODS = ("aligned", "shuffled", *BRANCHES, "empty", "empirical", "prior4", "all", "none", "install")
PATHS = tuple(str(i) for i in range(1, 13))
EMPTY = dict.fromkeys(BRANCHES)
SIGN_ONLY = {k: [1, 25, 1000, 20, 0, 0] for k in BRANCHES}
BOUNDS = ((0, 127), (25, 2000), (1000, 6000), (1, 256), (0, 1000), (0, 1))


def _check(ok, text):
    if not ok:
        raise ValueError(text)


def _same(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def _validate(rows, size):
    _check(isinstance(rows, (list, tuple)) and len(rows) == size
           and all(isinstance(r, (list, tuple)) and len(r) == 4
                   and all(type(v) is int and abs(v) <= 10000 for v in r) for r in rows),
           "Malformed numerical sample")


def _program(program):
    _check(type(program) is dict and set(program) == set(BRANCHES), "Missing branch")
    for key, spec in program.items():
        _check(type(spec) is list and len(spec) == 6 and
               all(type(v) is int and a <= v <= b for v, (a, b) in zip(spec, BOUNDS))
               and (key != "reject" or spec[0] < 16), "Invalid "+key+" specification")


def _observation(h, x, y, z):
    """Initial action, observable cell inputs, incremental earnings, initial loss."""
    available = max(0, y)+max(0, z)
    if x <= 0:
        return "reject", (h, x, 0), y+(z if y > -x else 0), available
    if y <= -x:
        return "rollback", (h, x, y), z, available-y
    return "accept", (h, x, y), -z, available-y-z


def _context(rows):
    out = {k: [] for k in BRANCHES}
    for row in rows:
        key, features, increment, _ = _observation(*row)
        out[key].append((features, increment))
    return out


def _permute(examples, path, key):
    prefix = f"vf-operator-permute-v1|{path}|{key}|"
    order = sorted(range(len(examples)), key=lambda i: sha256((prefix+str(i)).encode("ascii")).digest())
    # The destination features stay in their original within-branch order.
    return [(features, examples[j][1]) for (features, _), j in zip(examples, order, strict=True)]


def _key(spec, features):
    mask, dh, dx = spec[:3]
    h, x, y = features
    sign = lambda n: (n > 0)-(n < 0)
    values = (sign(h), min(abs(h)//dh, 5), sign(x), min(abs(x)//dx, 5),
              sign(y), min(abs(y)//dx, 5), sign(x+y))
    return tuple(v for i, v in enumerate(values) if mask & (1 << i))


def _table(spec, examples):
    """Each distinct prefix length identifies a unique backoff mask."""
    counts, gains = Counter(), Counter()
    for features, gain in examples:
        key = _key(spec, features)
        shortest = 0 if spec[5] else len(key)
        for length in range(len(key), shortest-1, -1):
            cell = key[:length]
            counts[cell] += 1
            gains[cell] += gain
    # Retain supported negative decisions so they cannot fall through to a parent.
    return {cell: gains[cell] > n*spec[4] for cell, n in counts.items() if n >= spec[3]}


def _switch(spec, table, features):
    key = _key(spec, features)
    while key not in table:
        if not key or not spec[5]:
            return False
        key = key[:-1]
    return table[key]


def _status(generation, failure, ab):
    if failure:
        return "failed"
    if generation == 1:
        return "initialize"
    if ab[0] <= 0:
        return "reject"
    return "rollback" if sum(ab) <= 0 else "accept"


def _histories(histories):
    """Check chronology for both interfaces, including the always-install path."""
    _check(type(histories) is dict and set(histories) == set(PATHS), "Expected twelve paths")
    versions, failures, actions = {}, Counter(), Counter()
    for path in PATHS:
        events = histories[path]
        _check(type(events) is list and len(events) == 5, "Expected five generations")
        retained, installed = [EMPTY], [EMPTY]
        for g, event in enumerate(events, 1):
            slot = f"g{g}-p{path}"
            _check(type(event) is dict and set(event) == {"before", "proposal", "error", "action",
                   "retained", "old", "trial", "savings", "slot"} and event["slot"] == slot,
                   "Event identity "+slot)
            offer, failure = event["proposal"], event["error"]
            if failure is None:
                _program(offer)
            else:
                _check(type(failure) is str and failure.strip() and offer is None, "Failure status "+slot)
                failures[failure] += 1
            _check(_same(event["before"], retained[-1]), "Unexpected parent "+slot)
            for name in ("old", "trial"):
                values = event[name]
                _check(type(values) is list and len(values) == 3 and
                       all(type(r) is dict and type(r.get("loss")) is int and r["loss"] >= 0
                           for r in values), "Incomplete scores "+slot)
            if failure:
                _check(_same(event["old"], event["trial"]), "Nonzero change on failure "+slot)
            gains = [a["loss"]-b["loss"] for a, b in zip(event["old"], event["trial"], strict=True)]
            status = _status(g, failure, gains[:2])
            _check(_same(gains, event["savings"]) and event["action"] == status, "Wrong decision "+slot)
            actions[status] += 1
            retained.append(offer if status in ("initialize", "accept") else retained[-1])
            installed.append(offer if failure is None else installed[-1])
            _check(_same(retained[-1], event["retained"]), "Incorrect inheritance "+slot)
        versions[path] = retained, installed
    return versions, dict(actions=dict(actions), failures=sum(failures.values()), failure_types=dict(failures))


def verify_development(histories, adaptation, blocks):
    """Check all 60 choices and all 360 parent/proposal numerical assessments."""
    _validate(adaptation, 5760)
    _, summary = _histories(histories)
    _check(type(blocks) is dict and set(blocks) == set(range(1, 13)) and
           all(type(c) is int and len(blocks[c]) == 15 for c in blocks), "Incomplete development split")
    context, tables = _context(adaptation), {}

    def score(program, batch):
        decisions = {}
        for name, spec in program.items():
            if spec is not None:
                key = name, tuple(spec)
                if key not in tables:
                    tables[key] = _table(spec, context[name])
                decisions[name] = tables[key]
        rows, loss = {name: [0]*6 for name in BRANCHES}, 0
        for features, n in batch.items():
            branch, inputs, value, baseline = _observation(*features)
            loss += n*baseline
            r = rows[branch]
            r[0] += n
            if branch in decisions and _switch(program[branch], decisions[branch], inputs):
                loss -= n*value
                r[1] += n
                if value > 0:
                    r[2] += n
                    r[4] += n*value
                elif value < 0:
                    r[3] += n
                    r[5] -= n*value
        return dict(loss=loss, branches=rows)

    reference = None
    for path in PATHS:
        series = blocks[int(path)]
        seen = Counter()
        for g, event in enumerate(histories[path], 1):
            gains = []
            for i in range(3):
                if i == 2:
                    _check(_status(g, event["error"], gains) == event["action"],
                           "A/B selection mismatch "+event["slot"])
                block = series[(g-1)*3+i]
                _validate(block, 2304)
                sample = Counter(map(tuple, block))
                seen.update(sample)
                old = score(event["before"], sample)
                trial = score(event["proposal"] or event["before"], sample)
                _check(_same(old, event["old"][i]) and _same(trial, event["trial"][i]),
                       f"Branch counts or losses differ {event['slot']} batch {i+1}")
                gains.append(old["loss"]-trial["loss"])
            _check(gains == event["savings"], "Raw savings mismatch "+event["slot"])
        if reference is None:
            reference = seen
        _check(seen == reference, "Different case multisets between paths")
    return dict(paths=12, decisions=60, batches=180, assessments=360, branch_rows=1080,
                distinct_tables=len(tables), adaptation={k: len(v) for k, v in context.items()}, **summary)


def _project(groups):
    """Represent every action change as an additive correction to empty-rule loss."""
    fixed = {k: [] for k in ("empty", "prior4", "all", "none")}
    cells = {k: defaultdict(Counter) for k in BRANCHES}
    signs = {k: Counter(positive=0, negative=0) for k in BRANCHES}
    for i, group in enumerate(groups):
        _validate(group, 80)
        totals, present = Counter(), set()
        for h, x, y, z in group:
            key, features, benefit, baseline = _observation(h, x, y, z)
            cells[key][features][i] += benefit
            if benefit:
                present.add((key, "positive" if benefit > 0 else "negative"))
            cap = max(y, 0)+max(z, 0)
            prior = x+4*h
            totals["empty"] += baseline
            totals["prior4"] += cap-(y if prior > 0 else 0)-(z if prior > 0 and prior+y > 0 else 0)
            totals["all"] += cap-y-z
            totals["none"] += cap
        for branch, sign in present:
            signs[branch][sign] += 1
        for method in fixed:
            fixed[method].append(totals[method])
    return fixed, cells, {k: dict(v) for k, v in signs.items()}


def verify_external(histories, adaptation, groups, losses):
    """Check each group loss with no intermediate rounding, using the given adaptation order.

    Permutations change the destination labels, never the destination features.
    All alignment conditions use retained programs. Installation has its own
    delivery history and uses aligned benefits.
    """
    _validate(adaptation, 4000)
    versions, summary = _histories(histories)
    _check(isinstance(groups, (tuple, list)) and len(groups) >= 200, "Insufficient external groups")
    _check(type(losses) is dict and set(losses) == set(METHODS), "Wrong external controls")
    fixed, cells, signs = _project(groups)
    context = _context(adaptation)
    cache = {}
    zero = [0]*len(groups)
    comparisons = 0
    for path in PATHS:
        retained, installed = versions[path]
        shuffled = {k: _permute(v, path, k) for k, v in context.items()}

        def correction(k, spec, permuted):
            if spec is None:
                return zero
            cache_key = (path if permuted else None, k, tuple(spec))
            if cache_key not in cache:
                table = _table(spec, shuffled[k] if permuted else context[k])
                values = [0]*len(groups)
                for features, changes in cells[k].items():
                    if _switch(spec, table, features):
                        for index, amount in changes.items():
                            values[index] += amount
                cache[cache_key] = values
            return cache[cache_key]

        for method in METHODS:
            paths = losses[method]
            _check(isinstance(paths, dict) and set(paths) == set(PATHS)
                   and isinstance(paths[path], list) and len(paths[path]) == 6, "Missing curve "+method)
            for g, observed in enumerate(paths[path]):
                if method in fixed:
                    values = fixed[method]
                else:
                    current = (SIGN_ONLY if method == "empirical" else
                               installed[g] if method == "install" else retained[g])
                    deltas = [correction(k, current[k], method in ("shuffled", k)) for k in BRANCHES]
                    values = [base-a-b-c for base, a, b, c in zip(fixed["empty"], *deltas, strict=True)]
                _check(isinstance(observed, list) and len(observed) == len(groups),
                       f"Group shape {method} path {path} G{g}")
                for i, (value, actual) in enumerate(zip(values, observed, strict=True)):
                    if type(actual) not in (float, int) or actual != value/(200*80):
                        raise ValueError(f"Loss mismatch {method} path {path} G{g} group {i+1}")
                comparisons += len(groups)
    return dict(paths=12, methods=len(METHODS), checkpoints=6, groups=len(groups),
                verified_losses=comparisons, distinct_tables=len(cache), permutations=12*len(BRANCHES),
                adaptation={k: len(v) for k, v in context.items()}, support=signs, **summary)
