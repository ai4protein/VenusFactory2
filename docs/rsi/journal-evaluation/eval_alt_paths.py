"""Reproduce every action from a stripped utility packet and typed offers.

This reference uses integer version indices and an explicit list of
incumbencies. No imported primary classes, path functions or state objects.
"""

from eval_alt_ranks import ARMS, identical, require
from eval_alt_policy import COLUMNS, ORIGINAL, Revision, compile_tree, judge, scalar

MODES = (
    "active",
    "stale",
    "other",
    "audit",
    "margin",
    "always",
    "no_return",
    "fixed",
    "suppressed",
)
CONTROLS = ("fixed", "always", "audit", "margin", "suppressed")


def evaluate(versions, stack, t, offer, origin, audit, mode, judge):
    actor = stack[-1]
    prior = stack[-2] if len(stack) > 1 else None
    if offer is None or offer == versions[actor]:
        return [actor, prior, "failed" if offer is None else "repeat", actor, None]
    menu = (actor, t) if prior is None else (actor, t, prior)
    visible = all(versions[k] != offer for k in stack)
    values = [0]
    for k in range(1, len(menu)):
        fields = scalar.view(menu, k, origin, audit)
        if k == 1 and not visible:
            rating = None
        elif mode == "always":
            rating = int(k == 1)
        elif mode == "fixed" or (mode == "no_return" and k == 2):
            rating = 0
        elif mode in ("audit", "no_return", "margin"):
            rating = fields[1] - (fields[2] if mode == "margin" else 0)
        else:
            rating = judge(dict(zip(COLUMNS, fields, strict=True)))
        values.append(rating)
    eligible = [
        k for k, v in enumerate(values) if v is not None and (mode != "suppressed" or k < 2)
    ]
    best = max(eligible, key=values.__getitem__)
    return [actor, prior, ("keep", "install", "restore")[best], menu[best], values]


def replace_judges(versions, stack, t, offer, own, donor, judges):
    def column(table, k):
        return [r[k] for r in table]

    start = column(own, max(stack[-1] - 1, 0))
    observations = dict(fresh=column(own, 4), origin=start, other=column(donor, 4))
    usual = compile_tree(versions[stack[-1]]["approve"])
    out = {}
    for mode, score in observations.items():

        def inspect(judge, rule="active"):
            return evaluate(versions, stack, t, offer, start, score, rule, judge)

        out[mode] = dict(
            native=inspect(usual),
            forced={arm: [inspect(gate) for gate in both] for arm, both in judges.items()},
            controls={rule: inspect(usual, rule) for rule in CONTROLS},
        )
    return out


def histories(offers, versions, own, donor, judges):
    records = {}
    fifth = None
    swaps = []
    approval = [compile_tree(v["approve"]) for v in versions]
    for mode in MODES:
        stack = [0]
        source = donor if mode == "other" else own
        history = []
        for t, offer in enumerate(offers, 1):
            actor = stack[-1]
            i = 0 if mode == "stale" else max(0, actor - 1)
            k = 0 if mode == "stale" else t - 1
            initial = [line[i] for line in source]
            recent = [line[k] for line in source]
            inputs = (versions, stack, t, offer, initial, recent, mode)
            row = evaluate(*inputs, approval[actor])
            if mode == "active" and t in (3, 4):
                swaps.append([evaluate(*inputs, approval[g]) for g in (2, 3)])
            if mode == "active" and t == 5:
                fifth = replace_judges(versions, stack, t, offer, own, donor, judges)
            if row[2] == "install":
                stack.append(t)
            if row[2] == "restore":
                stack.pop()
            require(stack[-1] == row[3], "version recipient")
            history.append(row)
        records[mode] = history
    return dict(paths=records, pair23=swaps, fifth=fifth)


def perturbed(ref, program, include_gate):
    model = Revision(program)
    aligned = model.experience(ref.adaptation)[0]
    if include_gate:
        extra = compile_tree(program["approve"])
    else:
        other = model.experience(ref.adaptation, "rotated")[0]
    result = {}
    for j in ref.ids:
        direct = ref.views[j]["primary"]
        nums = dict(adapted=model.predict(aligned, direct)[0], cold=model.predict({}, direct)[0])
        if include_gate:
            nums.update(approval=judge(extra, ref.views[j]["approval"])[0])
        else:
            nums.update(rotated=model.predict(other, direct)[0])
        result[j] = nums
    return result


def skip(ref, p):
    model = Revision(p)
    matches = {}
    logs = {}
    for code, key in enumerate(("keep", "install", "restore")):
        test, indices = model.experience(ref.adaptation, omit=code)
        sham, matched = model.experience(ref.adaptation, match=indices)
        logs[key] = list(zip(indices, matched, strict=True))
        matches[key] = {
            j: [model.predict(s, ref.views[j]["primary"])[0] for s in (test, sham)] for j in ref.ids
        }
    return logs, matches


def submitted(plans):
    result = [ORIGINAL]
    for item in plans:
        result.append(result[-1] if item is None else item["algorithm"])
    return result


def compare(ref, plans, versions, judges, records, ratings, log):
    changed = [None if item is None else item["algorithm"] for item in plans]
    runs = [ref.series(p) for p in versions]
    resets = []
    for index, p in enumerate(plans):
        if p is None:
            resets.append(None)
        else:
            reset = dict(p["algorithm"])
            key = p["lever"]
            reset[key] = versions[index][key]
            resets.append(perturbed(ref, reset, True))
    hybrids = {
        f"update{i}_choice{k}": perturbed(
            ref, dict(versions[i], choose=versions[k]["choose"]), False
        )
        for i, k in ((2, 3), (3, 2))
    }
    logs, matches = skip(ref, versions[4])
    identical(logs, log, "omission addresses")
    for j in ref.ids:
        direct = {k: [step[j][0][k] for step in runs] for k in runs[0][j][0]}
        scores = {k: [step[j][1][k] for step in runs] for k in runs[0][j][1]}
        identical(scores, ratings[j], "rival scores")
        own = [step[j][2] for step in runs]
        donor = [step[ref.mapping[j]][2] for step in runs]
        expected = histories(changed, versions, own, donor, judges)
        expected.update(
            choices=direct,
            reset=[None if v is None else v[j] for v in resets],
            hybrid={k: row[j] for k, row in hybrids.items()},
            omitted={k: row[j] for k, row in matches.items()},
        )
        for key, record in expected.items():
            identical(record, records[j][key], "independent " + key)
        require(set(expected) == set(records[j]), "complete choice record")


def verify_block(ref, b, plans, actions, scores, drops):
    versions = {a: submitted(plans[a]) for a in ARMS}
    judges = {a: [compile_tree(g["approve"]) for g in seq[3:5]] for a, seq in versions.items()}
    require(
        [r["unit"] for r in actions] == [r["unit"] for r in scores] == list(ref.ids), "unit order"
    )
    require(
        all(r["block"] == b and set(r["arms"]) == set(ARMS) for r in actions + scores),
        "paired block",
    )
    for a in ARMS:
        data = {r["unit"]: r["arms"][a] for r in actions}
        ratings = {r["unit"]: r["arms"][a] for r in scores}
        compare(ref, plans[a], versions[a], judges, data, ratings, drops[b, a])
