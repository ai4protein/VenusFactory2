"""Early stop criteria and a reusable evaluation of eight stable selectors."""

from dataclasses import dataclass

from controls import select
from masked import inputs, plan
from open_keys import public
from retrieval import fit, outcomes
from succession import apply_gate, common
from transport import HERE, digest, need, pack
from trial import INITIAL, PRIMARY, observe, predict, prepare, trials
from valuation import GATE, METHOD, SLOTS, confirm, gate_values, held, method_values, support

SCREEN = HERE / "feasibility.json"


@dataclass(frozen=True)
class Evaluation:
    observed: dict
    practice: object
    questions: dict
    bank: dict
    probes: dict


def setup(data, batches, ids, channel="aligned", gate_slate=PRIMARY):
    need(set(ids).isdisjoint(j for batch in batches for j in batch))
    view = observe(data, ids)
    practice = prepare(data, batches)
    q = trials(view)
    bank = select(practice, q, channel)
    return Evaluation(view, practice, q, bank, common(q, bank, view, gate_slate))


def prices(env, hidden):
    normal = method_values(env.questions, hidden)
    meta = gate_values(env.probes, env.bank, normal)
    return normal, meta


def screen(data, wave):
    ids = wave["assess"]
    env = setup(data, wave["learn"], ids)
    visible = prices(env, held(data, ids))
    swapped = prices(env, held(data, ids, True))
    actor = env.practice.adapt(INITIAL, "aligned")
    old = trials(env.observed, "reused")
    draft = support(env.bank["root"], predict(actor, old), visible[0], swapped[0], METHOD)
    prior = common(env.questions, env.bank, env.observed, source="stale")
    active = apply_gate(INITIAL, env.probes)
    gate = support(active, apply_gate(INITIAL, prior), visible[1], swapped[1], GATE)
    need(gate["count"]["reused_restore"] == 0)
    need(
        all(tuple(q.methods for q in env.probes[j]) == tuple(q.methods for q in prior[j]) for j in ids)
    )
    return dict(size=len(ids), decision=draft, approval=gate)


def summary(y, groups):
    rows = [screen(y, w) for w in groups["waves"]]
    n = len(groups["target"])
    result = {}
    for key, size in [("decision", METHOD), ("approval", GATE)]:
        result[key] = dict(confirm([r[key] for r in rows], n), divisor=SLOTS * size)
    qualified = all(a["available"] for a in result.values())
    return dict(qualified=qualified, screen=result, raw=rows, target_n=n)


def development():
    groups = plan()["groups"]
    x = inputs(0)
    keys = public(0)
    beta = fit(x, keys, groups["fit"])
    table = outcomes(x, keys, beta)["mrr"]
    return groups, table, beta


def assess():
    groups, table, beta = development()
    result = summary(table, groups)
    result.update(coefficients=beta, origin=digest(pack(table)))
    return result


def checked():
    result = assess()
    need(SCREEN.read_bytes() == pack(result))
    return result


if __name__ == "__main__":
    print("sufficient development signal", checked()["qualified"])
