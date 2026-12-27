"""Independent replay of the frozen replacement experiment from its public inputs.

Only the audit interpreters are reused. No primary evaluator or data access.
"""
from collections import Counter, defaultdict
from fractions import Fraction as Q

from check_revision import BRANCHES, identical, instructions, slot_name, vote
from check_transfer import _policy


POLICIES = ("self", "rotated", "fixed", "joint", "accept", "withdraw", "refuse",
            "shadow_fixed", "shadow_joint")
ZERO = Q()


def _check(ok, where):
    if not ok:
        raise ValueError("Replacement audit disagreement at " + where)


def _programs(revisions):
    scheduled = {slot_name(g, p, branch) for branch in BRANCHES
                 for g in range(1, 6) for p in range(3)}
    slots = revisions["slots"]
    _check(type(slots) is dict and set(slots) == scheduled, "revision roster")
    codes = {"zero": (instructions(0), instructions(0))}
    for slot in scheduled:
        # A failed birth has no proposal even when its writer carried a rule forward.
        candidate = slots[slot]["program"]
        if candidate is not None:
            _check(type(candidate) is dict and set(candidate) == {"entry", "keep"}, slot)
            codes[slot] = tuple(instructions(candidate[k]) for k in ("entry", "keep"))
    return codes


def _returns(code, episode):
    """Run one linked calibration episode from scratch, omitting warm-up payoffs."""
    decisions, _ = _policy(code, episode, False)
    values = []
    for i in range(1, 5):
        total = ZERO
        for j, (_, _, b, c) in enumerate(episode[i]):
            enter, keep = decisions[4*i+j]
            if enter:
                total += (b+c*keep)/2
        values.append(total/4)
    return tuple(values)


def _judge(policy, code, x, y, history, joint, trial=None):
    """A missing trial denotes the first decision, before either outcome."""
    stage = int(trial is not None)
    early = (x+y > 0,)
    cell = (*early, trial > 0) if stage else early
    score = (x+y+trial)/3 if stage else (x+y)/2
    if policy in ("self", "rotated"):
        return vote(code[stage], score, abs(x-y)/2, history.get(cell, ()))
    if policy in ("fixed", "shadow_fixed"):
        return score > 0
    if policy in ("joint", "shadow_joint"):
        return score+joint.get(cell, ZERO) > 0
    return policy == "accept" or (policy == "withdraw" and not stage)


def _batch(policy, codes, current, signals, history, joint):
    """Vote with three separate incumbent rules before sharing any feedback."""
    def judge(p, trial=None):
        x, y = signals[p][:2]
        return _judge(policy, codes[current[p]], x, y, history, joint, trial)

    active = sorted(signals)
    entry = {p: judge(p) for p in active}
    forced = {p: judge(p, signals[p][2]) for p in active}
    donors = active[1:]+active[:1] if policy == "rotated" else active
    update = defaultdict(list)
    for p, donor in zip(active, donors, strict=True):
        x, y = signals[p][:2]
        b, c = signals[donor][2:]
        k = judge(p, b)
        update[x+y > 0,].append(((b+k*c)/2, entry[p]))
        update[x+y > 0, b > 0].append((c, k))
    for key, observations in update.items():
        # The joint gate sums wave means. Trees see all earlier observations.
        joint[key] += sum(v for v, _ in observations)/len(observations)
        history[key].extend(observations)
    return {p: (entry[p], forced[p]) for p in active}


def _event(g, p, incumbent, slot, base, signal, decision):
    row = dict(g=g, p=p, incumbent=incumbent, slot=slot, action=None, forced=None,
               next_rule=incumbent, signals=None, gain="0", absolute=str(base), costs=None)
    if signal is None:
        return row
    enter, keep = decision
    b, c = signal[2:]
    action = ("A" if keep else "W") if enter else "R"
    gain = (b+keep*c)/2 if enter else ZERO
    best_trial = max(b, b+c)/2
    oracle = max(ZERO, best_trial)
    costs = [ZERO]*4
    if enter:
        costs[1] = oracle-best_trial
        costs[3 if keep else 2] = best_trial-gain
    else:
        costs[0] = oracle
    _check(sum(costs)+gain == oracle and min(costs) >= 0, "regret")
    row.update(action=action, forced=keep, next_rule=slot if action == "A" else incumbent,
               signals=list(map(str, signal)), gain=str(gain), absolute=str(base+gain),
               costs=list(map(str, costs)))
    return row


def _run(branch, policy, codes, scores, n, self_rows):
    shadow = policy.startswith("shadow_")
    history, joint = defaultdict(list), defaultdict(Q)
    current = ["zero"]*3
    rows = []
    for g in range(1, 6):
        if shadow:
            current = [self_rows[3*(g-1)+p]["incumbent"] for p in range(3)]
        slots = [slot_name(g, p, branch) for p in range(3)]
        base, signals = [], {}
        for p, slot in enumerate(slots):
            old = scores(g, current[p])
            base.append((old[2]+old[3])/2)
            if slot in codes:
                new = scores(g, slot)
                signals[p] = tuple(a-b for a, b in zip(new, old, strict=True))
        choices = _batch(policy, codes, current, signals, history, joint)
        for p, slot in enumerate(slots):
            row = _event(g, p, current[p], slot, base[p], signals.get(p), choices.get(p))
            rows.append(row)
            current[p] = row["next_rule"]
    summary = dict(gain=str(sum(Q(r["gain"]) for r in rows)/15),
                   absolute=str(sum(Q(r["absolute"]) for r in rows)/15),
                   regret=str(sum((Q(v) for r in rows for v in r["costs"] or ()), ZERO)),
                   counts=dict(Counter(r["action"] or "missing" for r in rows)))
    extra = None if shadow else [[str(sum(scores(g, key))/4) for key in current]
                                 for g in range(6, n+1)]
    return dict(rows=rows, summary=summary, final=None if shadow else current, extra=extra)


def _expected(revisions, episodes):
    _check(type(episodes) is tuple and len(episodes) <= 8, "episode roster")
    for episode in episodes:
        _check(type(episode) is tuple and len(episode) == 5, "episode shape")
        for wave in episode:
            _check(type(wave) is tuple and len(wave) == 4, "wave shape")
            for offer in wave:
                _check(type(offer) is tuple and len(offer) == 4 and
                       all(type(x) is Q for x in offer), "four exact signals")
    if len(episodes) < 5:
        return dict(insufficient=True, branches={})
    codes = _programs(revisions)
    cache = {}

    def scores(g, key):
        # Equal code can share a numerical score, never a birth or an incumbent ID.
        pair = g, codes[key]
        if pair not in cache:
            cache[pair] = _returns(codes[key], episodes[g-1])
        return cache[pair]

    branches = {}
    for branch in BRANCHES:
        policies = {}
        for name in POLICIES:
            common = policies["self"]["rows"] if name.startswith("shadow_") else None
            policies[name] = _run(branch, name, codes, scores, len(episodes), common)
        branches[branch] = policies
    return dict(insufficient=False, branches=branches)


def verify(revisions, episodes, report):
    """Check 27 paths and every submitted row, aggregate and reserved score."""
    try:
        expected = _expected(revisions, episodes)
        identical(report["insufficient"], expected["insufficient"], "insufficient")
        published = report["branches"]
        _check(type(published) is dict and published.keys() == expected["branches"].keys(),
               "branches")
        for branch, expected_paths in expected["branches"].items():
            paths = published[branch]
            _check(type(paths) is dict and paths.keys() == expected_paths.keys(), branch)
            for policy, target in expected_paths.items():
                location = f"{branch}/{policy}"
                observed = paths[policy]
                rows = observed["rows"]
                _check(type(rows) is list and len(rows) == 15, location + "/rows")
                for i, row in enumerate(target["rows"]):
                    for key, value in row.items():
                        identical(rows[i][key], value, f"{location}/rows/{i}/{key}")
                for key in ("summary", "final", "extra"):
                    identical(observed[key], target[key], f"{location}/{key}")
    except (TypeError, KeyError, IndexError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError("Malformed replacement input") from exc
    count = len(expected["branches"])*len(POLICIES)
    return dict(episodes=len(episodes), paths=count, rows=15*count,
                insufficient=expected["insufficient"])
