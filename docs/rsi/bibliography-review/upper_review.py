"""Independent replay of the three upper votes on the original paired offers."""
from dataclasses import replace

import learning as l
from review_index import DEVELOPMENT
from tally import need, wire


_ARMS = ("linked", "concealed", "reassigned", "fresh")
_DEFAULT = l.policy(l.START)
_START = l.fingerprint(l.START)


def _differences(paths, candidate, parent, r):
    proposed, incumbent = paths[candidate], paths[parent]
    stages = []
    for start in range(0, 4*r, r):
        gain = sum(proposed[k]["realized"] - incumbent[k]["realized"]
                   for k in range(start, start+r))
        value, rem = divmod(gain, 4*r)
        need(rem == 0, "fractional upper observation")
        stages.append(value)
    return tuple(stages)


def _score(weights, offer):
    return sum(w * offer[i] for i, w in enumerate(weights))


def _judge(policy, offer):
    votes = [_score(row, offer) > cut
             for row, cut in zip(policy.weights, policy.cuts, strict=True)]
    action = votes.index(False) if False in votes else 3
    _, b, c, d = offer
    realized = sum(offer[1:action+1])
    install = c + max(0, d)
    costs = [0]*6
    for j, value in enumerate((b + max(0, install), install, d)):
        if j > action:
            break
        if votes[j]:
            costs[2*j+1] = max(0, -value)
        else:
            costs[2*j] = max(0, value)
    need(realized + sum(costs) == max(0, b, b+c, b+c+d), "upper cost identity")
    return dict(prefix=list(offer), cuts=list(policy.cuts), votes=votes,
                action=action, costs=costs, realized=realized)


def _refit(prior, history):
    """Enumerate every relevant integer cutoff on at most four earlier offers."""
    if not history:
        return prior
    cuts = list(prior.cuts)
    future = [0]*len(history)
    for j in (2, 1, 0):
        weights = prior.weights[j]
        scale = sum(map(abs, weights))
        pairs = [(_score(weights, x), x[j+1] + tail)
                 for x, tail in zip(history, future, strict=True)]
        choices = {prior.cuts[j]} | {k for s, _ in pairs for k in (s-1, s)}

        def objective(cut):
            payoff = sum(v for s, v in pairs if s > cut)
            shift = abs(cut - prior.cuts[j])
            return scale*payoff - prior.penalty[j]*shift, -shift, -cut

        cuts[j] = max(choices, key=objective)
        future = [v if s > cuts[j] else 0 for s, v in pairs]
    old = sum(_judge(prior, x)["realized"] for x in history)
    return replace(prior, cuts=tuple(cuts)) if sum(future) > old else prior


def _line(state, row, paths, r):
    parent, prior, history = state
    program = row["program"]
    candidate = None if program is None else l.fingerprint(program)
    need(row["parent"] == parent, "upper parent")
    if not r:
        status = "incomplete"
    elif candidate is None:
        status = "missing"
    elif candidate == parent:
        status = "duplicate"
    else:
        status = "offered"
    need(row["status"] == status, "upper status")
    actual = fixed = adaptive = None
    if status == "offered":
        offer = _differences(paths, candidate, parent, r)
        actual = _judge(_refit(prior, history), offer)
        # Both controls see precisely the same completed offers, even when a
        # control would have chosen a different incumbent in a previous year.
        fixed = _judge(_DEFAULT, offer)
        adaptive = _judge(_refit(_DEFAULT, history), offer)
        history += (offer,)
        if actual["action"] == 3:
            parent, prior = candidate, l.policy(program)
    need(row["installed"] == parent, "upper installation")
    need(wire(row["upper"]) == wire(actual), "upper decision")
    return (parent, prior, history), dict(actual=actual, fixed=fixed, adaptive=adaptive)


def replay(records):
    """Check a chronological development prefix and return fixed-offer replays."""
    need(type(records) is list and len(records) <= len(DEVELOPMENT), "development prefix")
    states = {(a, i): (_START, _DEFAULT, ()) for a in _ARMS for i in range(6)}
    output = []
    for g, record in enumerate(records, 1):
        need(type(record["generation"]) is int and record["generation"] == g
             and record["panel"] == str(DEVELOPMENT[g-1]), "calendar order")
        rows, paths = record["decisions"], record["paths"]
        need(set(rows) == set(_ARMS) and all(len(v) == 6 for v in rows.values()),
             "upper line coverage")
        if g == 1:
            for i in range(6):
                need(len({wire(rows[a][i]["program"]) for a in _ARMS}) == 1,
                     "shared first submission")
        r, extra = divmod(len(record["blocks"]), 16)
        need(extra == 0 and r <= 5 and type(paths) is dict, "upper panel size")
        expected = set()
        if r:
            for a, i in states:
                p = rows[a][i]["program"]
                expected.add(states[a, i][0])
                expected.add(_START if p is None else l.fingerprint(p))
        need(set(paths) == expected, "lower path coverage")
        for path in paths.values():
            need(len(path) == 4*r and all(type(x["realized"]) is int for x in path),
                 "lower episode totals")
        result = {a: [] for a in _ARMS}
        for a, i in states:
            states[a, i], item = _line(states[a, i], rows[a][i], paths, r)
            result[a].append(item)
        output.append(result)
    return output
