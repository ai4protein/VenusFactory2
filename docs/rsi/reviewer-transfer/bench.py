"""Plan blinded actions for a complete journal. No terminal losses enter a choice."""
from functools import lru_cache
from math import fsum
from frame import ARCHIVE, digest, need, pack
import authors
from controls import Linear, controls, features
from menu import ARMS, AUDIT, Selector, read_cases
from evaluation import mask, prepare
from agent.scientist.evidence_lab.review_allocation import assign, free, scores
from check_allocation import check

QUOTA = (7, 1, 1)
REGIMES = ("fixed", "adaptive", "free")
LOCK = "65ffbc5b2674462db5172d02b926e8b866133a6c1eb53ce9c24b4dd234273e47"


@lru_cache(maxsize=1)
def archive():
    need(digest((ARCHIVE / "judges.lock").read_bytes()) == LOCK)
    frozen, cost = authors.verify()
    need(authors.complete(cost))
    rules = {}
    for arm in ARMS:
        rows = sorted((r for r in frozen["lines"] if r["arm"] == arm), key=lambda x: x["line"])
        need([row["line"] for row in rows] == [0, 1, 2])
        rules[arm] = tuple(tuple(Selector(q) for q in row["active"]) for row in rows)
        need(all(line[0] == AUDIT and len(line) == 5 for line in rules[arm]))
    fixed = controls([j for wave in read_cases() for j in wave[0]])
    return rules, {k: fixed[k] for k in ("audit", "shrunk", "ridge")}


@lru_cache(maxsize=65000)
def rewards(rule, x):
    if isinstance(rule, Linear):
        def predicted(i):
            return round(1e6 * fsum(b*v for b, v in zip(rule.beta, features(x, i), strict=True)))
        row = (0, predicted(0), predicted(1))
    else:
        row = scores(rule, x)
    need(free(row) == rule.choose(x))
    return row


def allocation(rows, quota):
    result = assign(rows, quota)
    check(rows, result, quota)
    return result


def one(rows, baseline):
    original = tuple(free(x) for x in rows)
    return dict(fixed=allocation(rows, QUOTA),
                adaptive=allocation(rows, baseline), free=original)


def act(inputs, rules, fixed):
    """Input shape: journals x nine menus x ten audit/forecast features."""
    need(inputs and all(len(j) == 9 for j in inputs))
    quotas = []
    for journal in inputs:
        moves = [AUDIT.choose(x) for x in journal]
        quotas.append(tuple(moves.count(a) for a in range(3)))

    @lru_cache(maxsize=None)
    def apply(rule):
        decisions = [one(tuple(rewards(rule, x) for x in j), q)
                     for j, q in zip(inputs, quotas, strict=True)]
        return {mode: tuple(d[mode] for d in decisions) for mode in REGIMES}

    reference = {k: apply(v) for k, v in fixed.items()}
    # The audit winner always attains its own unconstrained maximum.
    need(reference["audit"]["free"] == reference["audit"]["adaptive"])
    paths = {k: [[apply(r) for r in line] for line in rows] for k, rows in rules.items()}
    need(all(line[0] == reference["audit"] for rows in paths.values() for line in rows))
    return dict(inputs=digest(pack(inputs)), quotas=quotas, rules=paths, reference=reference)


def blinded(panel, masked, orders):
    inputs, sets, models = prepare(panel, [masked])
    need(len(inputs) == len(orders) and all(sorted(order) == list(range(9)) for order in orders))
    shuffled = tuple(tuple(row[m] for m in order) for row, order in zip(inputs, orders, strict=True))
    return shuffled, sets, models


def plan(panel, batches):
    rules, fixed = archive()
    decisions = []
    for batch in batches:
        rows, orders = batch["rows"], batch["order"]
        x, _, _ = blinded(panel, mask([rows])[0], orders)
        decisions.append(act(x, rules, fixed))
    return decisions
