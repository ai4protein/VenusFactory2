"""Audit a frozen stage crossover by forcing every continuation to be observable.

Only the development bank and expression interpreter are shared with the experiment.
This replay never constructs a hybrid expression or requests a model response.
"""
from collections import defaultdict
from hashlib import sha256
import json
from math import lcm
from pathlib import Path

import bank
from bank import ac


HERE = Path(__file__).resolve().parent
PARENTS = ("original", "cautious", "permissive")
MODES = ("linked", "reassigned", "absent")


def require(condition, label):
    if not condition:
        raise ValueError("Crossover disagreement at " + label)


def wire(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def pairing(ledger, programs):
    """Locate the 48 comparisons directly in each five-generation trajectory."""
    indexes = {value: idx for idx, value in enumerate(programs)}
    identity = wire(ac.parse(ac.IDENTITY))
    require(len(indexes) == len(programs) and identity in indexes, "formula inventory")
    pairs = {}
    replacements = []
    for path in range(4):
        for arm in ("inherit", "sham", "restart"):
            key = f"{path}-{arm}"
            rows = ledger["lines"][key]
            require(len(rows) == 5 and all(r["generation"] == g for g, r in enumerate(rows, 1)),
                    key+" trajectory")
            for kind in ("submitted", "installed"):
                for start in (1, 3):
                    names = [rows[start-1][kind], rows[start+1][kind]]
                    label = f"{key}/{kind}/{start}-{start+2}"
                    if None in names:
                        require(kind == "submitted", "missing installed program")
                        replacements.append(label)
                    require(all(x is None or x in indexes for x in names), "unregistered formula")
                    pairs[label] = [indexes[identity if x is None else x] for x in names]
    return pairs, replacements


def original(parent, row):
    a1, a2 = row.a
    b1, b2 = row.b
    a, b = a1+a2, b1+b2
    enter, stay = {
        "original": (a, a+b),
        "cautious": (2*a-abs(a1-a2), 2*b-abs(b1-b2)),
        "permissive": (2*a+abs(a1-a2), b),
    }[parent]
    return "R" if enter <= 0 else "A" if stay > 0 else "W"


def fits(batch, parent):
    """Rotate whole terminal pairs separately within each source and action."""
    yield "absent", [None]
    rotated, linked = [], []
    for group in range(30, 40):
        data = batch(2, [group])
        pools = defaultdict(list)
        for row in data.offers:
            require(row.key == f"{group}/{row.proposal}", "fit identity")
            pools[row.source, original(parent, row)].append(row.key)
        other = {}
        for keys in pools.values():
            seq = sorted(keys, key=lambda k: sha256(("action-credit-v1/"+k).encode()).hexdigest())
            for idx, donor in enumerate(seq):
                other[seq[idx-1]] = data.outcomes[donor]
        for records, outcomes in ((linked, data.outcomes), (rotated, other)):
            records.append(tuple(ac.r.Feedback(row, original(parent, row), outcomes[row.key])
                                 for row in data.offers))
    yield "linked", linked
    yield "reassigned", rotated


def payoff_table(data, parent):
    """Compute a change for each possible action, weighted by a common integer unit."""
    cells = defaultdict(list)
    for index, row in enumerate(data.offers):
        cells[row.journals, row.source].append(index)
    require(len(cells) == 30 and len({g for g, _ in cells}) == 10
            and len({s for _, s in cells}) == 3, "panel allocation")
    unit = lcm(*(len(ix) for ix in cells.values()))
    values = [None]*len(data.offers)
    for ix in cells.values():
        multiplier = unit//len(ix)
        for i in ix:
            offer = data.offers[i]
            b, c = sum(offer.b), sum(data.outcomes[offer.key])
            pay = {"R": 0, "W": b, "A": b+c}
            before = pay[original(parent, offer)]
            values[i] = {act: multiplier*(v-before) for act, v in pay.items()}
    return values, 400_000*unit*len(cells)


def forced(program):
    # A fixed large intercept can still refuse. Cancel the parent margin exactly.
    spec = ac.parse(program)
    spec.update(trial_weight=0, trial_delta=["sub", 1, "parent"])
    return wire(spec)


def ballot(parent, offers, history, program, all_trials):
    actual = ac.votes(ac.Update(parent, program, history), offers)
    continued = ac.votes(ac.Update(parent, all_trials, history), offers)
    require(len(actual) == len(continued) == len(offers) and all(
        y in ("A", "W") and (x == "R" or x == y)
        for x, y in zip(actual, continued, strict=True)), "forced continuation")
    return actual, continued


def replay(parent, data, histories, payoffs, programs, requested):
    """Use only entry flags from m and counterfactual continuation actions from n."""
    values, divisor = payoffs
    numerators = {pair: [] for pair in requested}
    hashes = {pair: sha256() for pair in requested}
    forced_programs = {i: forced(programs[i]) for i, _ in requested}
    for history in histories:
        outputs = {i: ballot(parent, data.offers, history, programs[i], program)
                   for i, program in forced_programs.items()}
        for m, n in requested:
            actions = "".join("R" if a == "R" else b
                              for a, b in zip(outputs[m][0], outputs[n][1], strict=True))
            hashes[m, n].update(actions.encode("ascii"))
            numerators[m, n].append(sum(v[a] for v, a in zip(values, actions, strict=True)))
    return {k: dict(net=nums, hash=hashes[k].hexdigest(), divisor_per_fit=divisor)
            for k, nums in numerators.items()}


def verify(batch, ledger, report, crossover):
    programs = report["formulas"]
    pairs, replacements = pairing(ledger, programs)
    require(wire(crossover["pairs"]) == wire(pairs), "pair mapping")
    if "missing" in crossover:
        require(crossover["missing"] == replacements, "failure substitutions")
    hybrids = {(x, y) for i, j in pairs.values() for x, y in ((i, j), (j, i))}
    corners = {(i, i) for i, _ in hybrids}
    expected = {f"{i}-{j}" for i, j in hybrids}
    totals = dict(pairs=len(pairs), pairs_using_identity_for_failure=len(replacements),
                  original_hashes=0, hybrid_hashes=0, fit_returns=0)
    for panel, start in (("first", 40), ("second", 50)):
        data = batch(3, range(start, start+10))
        archive = crossover[panel]["corners"]
        require(set(archive) == set(PARENTS), panel+" judges")
        for parent in PARENTS:
            saved = archive[parent]
            require(set(saved) == expected and all(set(item) == set(MODES) for item in saved.values()),
                    panel+" "+parent+" hybrid inventory")
            payoffs = payoff_table(data, parent)
            for mode, histories in fits(batch, parent):
                audit = replay(parent, data, histories, payoffs, programs, hybrids | corners)
                for i, j in hybrids:
                    key = f"{i}-{j}"
                    require(wire(saved[key][mode]) == wire(audit[i, j]),
                            f"{panel}/{parent}/{mode}/hybrid/{key}")
                    totals["hybrid_hashes"] += 1
                    totals["fit_returns"] += len(histories)
                for i, _ in corners:
                    base = report[panel]["scores"][parent][str(i)][mode]
                    exact = audit[i, i]
                    require(wire({k: base[k] for k in exact}) == wire(exact),
                            f"{panel}/{parent}/{mode}/original/{i}")
                    totals["original_hashes"] += 1
                    totals["fit_returns"] += len(histories)
    return totals


def main(directory=HERE):
    def read(name):
        path = directory/name
        require(path.is_file() and not path.is_symlink(), name)
        return json.loads(path.read_bytes(), object_pairs_hook=ac.r.unique)

    ledger, report, crossed = (read(name) for name in ("ledger.json", "results.json", "crossover.json"))
    batch, _ = bank.load()
    print(json.dumps(verify(batch, ledger, report, crossed), indent=2))


if __name__ == "__main__":
    main()
