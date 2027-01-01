"""Second interpreter for the numerical rules. No import of the Scientist implementation."""
from functools import lru_cache
import re

RANK = "abcdefghijkl"
PROBE = "txhduvwzirc"
VIEW = "gsbfptxhdqrcokmna"
CREDIT = VIEW+"ylewj"
SYMBOLS = dict(rank=RANK, probe=PROBE, install=VIEW, restore=VIEW, update=CREDIT, select=CREDIT)
ZERO = dict(rank="100a", probe="100u", install="100g 4m", restore="100g 4m",
            update="60m 40y", select="25ee 100jj")


def check(ok):
    if not ok:
        raise ValueError("inconsistent numerical rule or history")


def nearest(a, b=1):
    value, left = divmod(abs(a), b)
    return (1 if a >= 0 else -1) * (value + int(left*2 >= b))


def signed(a, b=1):
    return max(-1000, min(1000, nearest(a, b)))


def polarity(value):
    return (int(value > 0)-int(value < 0))*1000


@lru_cache(maxsize=8192)
def read_terms(name, text):
    check(type(text) is str and 0 < len(text) <= 200 and name in SYMBOLS)
    parts = text.split(" ")
    check(1 <= len(parts) <= 16)
    result = []
    for word in parts:
        item = re.fullmatch(r"(-?[1-9][0-9]{0,2}|0)([a-z]{0,2})", word)
        check(item is not None)
        coef, factors = item.groups()
        check(coef != "0" or text == "0")
        check(name != "rank" or factors)
        check(all(k in SYMBOLS[name] for k in factors))
        check("".join(sorted(factors)) == factors)
        check(not result or result[-1][1] < factors)
        result.append((int(coef), factors))
    return tuple(result)


def canonical(rule):
    check(type(rule) is dict and rule.keys() == SYMBOLS.keys())
    for k, text in rule.items():
        read_terms(k, text)
    return rule


def score(rule, field, values):
    outcome = 0
    for w, term in read_terms(field, rule[field]):
        v = w * (1000**(2-len(term)))
        for key in term:
            v *= values[key]
        outcome += v
    return outcome


def bound(p):
    return min(990, max(10, p))


def estimate(cases, truth, rule):
    """Return all prefix and future forecasts, plus the design for the terminal correction."""
    check(len(cases) == 8 and len(truth) == 4)
    z, cold, with_support, shift = [], [], [], []
    groups = [p[0] >= p[3] for p in cases]
    for i, (base, rich, stratified, pooled, *attributes) in enumerate(cases):
        vec = [rich-base, stratified-base, pooled-base, 2*base-1000, *attributes]
        signals = dict(zip(RANK, vec, strict=True))
        q = bound(base + nearest(score(rule, "rank", signals), 100000))
        z.append(signals)
        cold.append(q)
        n = min(i, 4)
        if n == 0:
            with_support.append(q)
            continue
        err = [1000*truth[j]-cold[j] for j in range(n)]
        group = [err[j] for j in range(n) if groups[j] == groups[i]]
        row = dict(t=nearest(sum(err), n), x=nearest(sum(group), max(len(group), 1)), h=err[-1],
                   d=nearest(sum(map(abs, err)), n), u=nearest(sum(err), n+2), v=250*len(group), w=n*250,
                   z=1000 if groups[i] else -1000, i=rich-q, r=stratified-q, c=2*q-1000)
        shift.append(row)
        with_support.append(bound(q + nearest(score(rule, "probe", row), 100000)))
    return cold, with_support, z[4:], shift[-4:]


def loss(values, observed):
    return sum((1000*b-a)**2 for a, b in zip(values, observed, strict=True))


def compare(series, known, turn):
    check(1 <= turn <= 4 and len(known) == turn)
    prior = {k: [(1000*b-a)**2 for a, b in zip(row[:turn], known, strict=True)]
             for k, row in enumerate(series) if row is not None}
    future = [None if x is None else x[turn:turn+1 if turn < 4 else 8] for x in series]
    size = len(future[0])
    best = min(prior, key=lambda v: (sum(prior[v]), v))
    data = {}
    for k in set(prior)-{0}:
        gaps = [a-b for a, b in zip(prior[0], prior[k], strict=True)]
        offsets = [a-b for a, b in zip(future[k], future[0], strict=True)]
        data[k] = dict(g=signed(sum(gaps), 100*turn), s=signed(gaps[-1], 250),
                       b=signed(sum(prior[0]), 1000*turn), f=signed(sum(map(polarity, gaps)), turn),
                       p=signed(sum(map(abs, gaps)), 250*turn), t=signed(4*sum(offsets), size),
                       x=signed(4*sum(map(abs, offsets)), size), h=signed(2*sum(future[0])-1000*size, size),
                       d=signed(2*sum(future[k])-1000*size, size), q=signed(2000*sum(known)-1000*turn, turn),
                       r=1000*(k-1), c=1000*int(3-k in prior), a=turn*250)
    for k in data:
        data[k].update(o=data.get(3-k, {}).get("g", 0), k=data.get(3-k, {}).get("t", 0))
    return future, data, best


def credit(visible, action, state, future, labels):
    costs = [None if x is None else loss(x, labels) for x in future]
    observations = {}
    for i, row in visible.items():
        gain = costs[0]-costs[i]
        enacted = i == action
        diff = costs[0 if enacted else action]-costs[i]
        err = -1000 if enacted and diff < 0 else 1000 if not enacted and diff > 0 else 0
        observations[i] = dict(row, m=state[i-1], n=state[2-i], y=signed(gain, 250*len(labels)),
                               l=polarity(gain), e=err, w=1000*int(enacted), j=signed(diff, 250*len(labels)))
    return observations, costs


def remember(judge, events):
    state = [0, 0]
    for visible, action, future, observed in events:
        inputs, _ = credit(visible, action, state, future, observed)
        for i, row in inputs.items():
            state[i-1] = signed(score(judge, "update", row), 100000)
    return state


def journey(known, predictions, reviewers, *, authority="active", rotation=None):
    """None rotation is a live stack. Otherwise the shortest past-error stack provides common menus."""
    check(len(known) == 4 and len(predictions) == 5 and predictions[0] is not None)
    check(authority in ("active", "frozen", "empirical", "forget"))
    common = rotation is not None
    history, events, decisions = [0], [], []
    for v in range(1, 5):
        active = history[-1]
        offer = 1+(v-1+rotation) % 4 if common else v if predictions[v] is not None else None
        ix = [active, offer, history[-2] if len(history) > 1 else None]
        series = [None if k is None else predictions[k] for k in ix]
        future, visible, best = compare(series, known[:v], v)
        if authority == "empirical":
            choice, who, state = best, None, [0, 0]
        else:
            who = 0 if common or authority == "frozen" else active
            judge = reviewers[who]
            state = remember(judge, events) if authority != "forget" else [0, 0]
            choices = {0: 0}
            for i, row in visible.items():
                choices[i] = score(judge, "install" if i == 1 else "restore",
                                   dict(row, m=state[i-1], n=state[2-i]))
            choice = min(choices, key=lambda i: (-choices[i], i))
        decisions.append(([ix, who, state, choice, future], visible))
        if v < 4:
            events.append((visible, choice, future, known[v:v+1]))
        chosen = best if common else choice
        if chosen == 2:
            history.pop()
        elif chosen == 1:
            history.append(offer)
        check(history[-1] == ix[chosen])
    return decisions


def entries(path):
    return [row[0] for row in path]
