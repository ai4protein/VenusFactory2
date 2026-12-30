"""Two independent ranking calculations, separated by the first terminal observation."""

import external_protocol as p

# isort: split
# The preceding module registers the frozen evaluators before import.
import eval_alt_ranks as other
from external_protocol import inputs as ei
from external_protocol import need


def panel(entries, beta):
    need(len(entries) == 4)
    rows = [entry[3] for entry in entries]
    positions = tuple(e[4] for e in entries)
    metrics = ei.retrieval.panel(rows, positions, beta)
    observed = dict(zip(ei.retrieval.SCORES, map(ei.checked_panel, metrics), strict=True))
    columns = [other.forecast(value, beta) for value in rows]
    other.identical(observed, other.evaluate(columns, positions), "independent metric check")
    return observed


def rank(rows, beta, phase):
    need(phase in p.PHASES and len(beta) == 12)
    need(tuple(tuple(r[:3]) for r in rows) == tuple(p.vertices(phase)))
    values = {}
    for i in range(0, len(rows), 4):
        j, s, q = rows[i][:3]
        need(q in (0, 4))
        costs = panel(rows[i : i + 4], beta)
        values.setdefault(j, []).append(costs)
    return values


def packet(method, rows, beta):
    scores = rank(rows, beta, "visible")
    need(tuple(scores) == p.ORDERS)
    observations = []
    for j in p.ORDERS:
        units = scores[j]
        need(len(units) == (3 if j in p.TARGETS else 4))
        observations.append([j, [r["mrr"] for r in units], [r["reverse"] for r in units]])
    result = {"plan": method, "scope": 4, "observations": observations, "last": None}
    ei.decode(result, method, 4, p.BATCHES, p.TARGETS)
    return result


def truth(rows, beta):
    scores = rank(rows, beta, "terminal")
    need(tuple(scores) == p.TARGETS and all(len(v) == 1 for v in scores.values()))
    return {j: single[0] for j, single in scores.items()}


def coefficients():
    original = p.old.locked(p.old.ORIGIN / "capacity.json", p.old.BETA)
    beta = original["coefficients"]
    need(original["qualified"] is True and len(beta) == 12)
    need(all(type(b) is int for b in beta))
    return tuple(beta)
