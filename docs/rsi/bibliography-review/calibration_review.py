"""Post hoc comparisons on the same observed offers, never new trajectories.

Upper histories follow actual installations. Lower histories restart with each
submitted program and panel. The alternative votes cannot change subsequent
offers, ranking weights, observed hit counts or the identities of the parents.
"""
from copy import deepcopy

import check_path
import learning as l
import upper_review
from tally import need, wire


MODES = ("actual", "prior", "fixed", "adaptive")
DEFAULT = l.policy(l.START)
START = l.fingerprint(l.START)


def _scores(rule, offer):
    return [sum(w*offer[i] for i, w in enumerate(row)) for row in rule.weights]


def _decision(rule, history, offer):
    cuts = list(rule.cuts)
    if history:
        # After a replacement, rescore even the earlier pairs under the new rule.
        past = [(_scores(rule, x), x[1:]) for x in history]
        scales = [sum(map(abs, row)) for row in rule.weights]
        cuts = check_path.refit(past, cuts, scales, rule.penalty)
    votes = [v > c for v, c in zip(_scores(rule, offer), cuts, strict=True)]
    stop = (votes+[False]).index(False)
    payoffs = [sum(offer[1:1+n]) for n in range(4)]
    charges = [0]*6
    for j in range(min(stop+1, 3)):
        remainder = max(payoffs[j+1:])-payoffs[j]
        if stop == j:
            charges[2*j] = max(0, remainder)
        else:
            charges[2*j+1] = max(0, -remainder)
    need(sum(charges)+payoffs[stop] == max(payoffs), "decision accounting")
    return dict(prefix=list(offer), cuts=cuts, votes=votes, action=stop,
                costs=charges, realized=payoffs[stop])


def _four(prior, history, offer):
    return dict(actual=_decision(prior, history, offer),
                prior=_decision(prior, (), offer),
                fixed=_decision(DEFAULT, (), offer),
                adaptive=_decision(DEFAULT, history, offer))


def _lower(record, known):
    blocks = record["blocks"]
    if not blocks:
        return {}
    width = blocks[0]["questions"]
    need(all(type(b["questions"]) is int and b["questions"] == width for b in blocks),
         "inconsistent block width")
    results = {}
    shared = None
    for mark, path in record["paths"].items():
        program = known[mark]
        check_path.verify(program, path, width)
        observations = [(r["base"], r["solo"]) for r in path]
        need(shared is None or shared == observations, "different reference evidence")
        shared = observations
        history = []
        decisions = []
        prior = l.policy(program)
        for row in path:
            offer = tuple(row["prefix"])
            item = _four(prior, history, offer)
            need(wire(item["actual"]) == wire({k: row[k] for k in item["actual"]}),
                 "lower decision")
            decisions.append(item)
            history.append(offer)
        results[mark] = decisions
    return results


def _upper_offer(paths, proposal, parent):
    differences = [p["realized"]-q["realized"]
                   for p, q in zip(paths[proposal], paths[parent], strict=True)]
    count = len(differences)//4
    offer = []
    for start in range(0, len(differences), count):
        value, rem = divmod(sum(differences[start:start+count]), 4*count)
        need(rem == 0, "upper stage units")
        offer.append(value)
    return tuple(offer)


def _compare(records):
    checked = upper_review.replay(records)
    known = {START: l.START}
    history = {}
    installed = {}
    results = []
    for record, reference in zip(records, checked, strict=True):
        arms = record["decisions"]
        for lines in arms.values():
            for row in lines:
                program = row["program"]
                if program is not None:
                    known[l.fingerprint(program)] = program
        lower = _lower(record, known)
        generation = {}
        for arm, lines in arms.items():
            generation[arm] = []
            for i, row in enumerate(lines):
                key = arm, i
                past = history.setdefault(key, [])
                parent = installed.get(key, START)
                need(parent == row["parent"], "changed incumbent")
                program = row["program"]
                mark = l.fingerprint(program) if program is not None else None
                upper = dict.fromkeys(MODES)
                if row["status"] == "offered":
                    offer = _upper_offer(record["paths"], mark, parent)
                    upper = _four(l.policy(known[parent]), past, offer)
                    past.append(offer)
                    if upper["actual"]["action"] == 3:
                        installed[key] = mark
                need(installed.get(key, START) == row["installed"], "changed installation")
                observed = reference[arm][i]
                need(wire({m: upper[m] for m in observed}) == wire(observed), "upper replay")
                generation[arm].append(dict(status=row["status"], upper=upper,
                                            lower=deepcopy(lower.get(mark, []))))
        results.append(generation)
    return results


def compare(records):
    """Return comparisons indexed by [generation-1][arm][line].

    Each item contains status, upper[mode] and lower[episode][mode]. Modes
    are actual, the same prior without fitting, fixed default and adaptive
    default. Only offers have upper votes. A delivered duplicate still has
    its observed lower evaluation. Missing and incomplete rows have none.
    G1 is mirrored across arms as in the input and must be pooled only once.
    """
    try:
        return _compare(records)
    except (KeyError, TypeError, IndexError, AttributeError, RecursionError) as exc:
        raise ValueError("invalid numerical projection") from exc
