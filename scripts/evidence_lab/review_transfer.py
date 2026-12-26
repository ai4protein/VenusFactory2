"""Matched-admission evaluation of inherited review mechanisms on new documents."""
from __future__ import annotations

from collections import Counter
from math import fsum

from scripts.evidence_lab import run_review_inheritance as run

policy, transfer = run.policy, run.transfer
trial = transfer.ix.trial
CHAINS, G = run.CHAINS, range(6)
METHODS = policy.ARMS + tuple("common_"+a for a in policy.ARMS) + ("continue", "x", "xy")
N = 6*78
CRITICAL = 5.6041654785
TESTS = {
    "g1": ("inherit", 1), "reset": ("reset", 5), "state": ("inherit_state", 5),
    "continue": ("continue", 5), "x": ("x", 5), "xy": ("xy", 5),
    "late": ("inherit", 3), "common_g1": ("common_inherit", 1),
    "common_reset": ("common_reset", 5),
}
MARGIN = ("g1", "reset", "state", "x", "xy", "common_g1", "common_reset")


def offers(histories):
    """Convert the generator experiment to offers, retaining failed and unselected draws."""
    rules, suppliers = {}, {}
    for c in CHAINS:
        slots = {}
        for arm in ("active", "frozen", "state"):
            path = histories[f"{c}-{arm}"]
            if len(path) != 5:
                raise ValueError("Missing source round")
            for g, event in enumerate(path, 1):
                expected = f"g{g}-c{c}-"+("shared" if g == 1 else arm)
                source, candidate = event["before"], event["proposal"]
                if event["slot"] != expected or (candidate is None) != bool(event["error"]):
                    raise ValueError("Inconsistent source offer")
                target = candidate if candidate is not None else source
                pair = (trial._rule(source), trial._rule(target))
                if slots.setdefault(expected, pair) != pair:
                    raise ValueError("Inconsistent shared offer")
                rules[pair[0]], rules[pair[1]] = source, target
        suppliers[c] = Counter(slots.values())
        run.check(suppliers[c].total() == 13, "Expected thirteen offers")
    return rules, suppliers


def calibration(rows, bank, histories):
    if len(rows) != 63 or len({r["topic"] for r in rows}) != 63:
        raise ValueError("Missing historical topics")
    samples = [Counter(), Counter()]
    for row in rows:
        for block, cases in zip(samples, transfer.ordered(row["pools"], *bank), strict=True):
            block.update(cases)
    folds = []
    for block in samples:
        run.check(block.total() == 63*39, "Incomplete calibration")
        x, xy, _ = transfer.review.fit(trial.ZERO, block)
        run.check((x, xy) == tuple(transfer.audit.fit(trial.ZERO, block)[:2]), "Empirical disagreement")
        records = {}
        for c in CHAINS:
            for arm in policy.ARMS:
                checkpoints = [policy.INITIAL]+[e["retained"] for e in histories[f"{c}-{arm}"]]
                if len(checkpoints) != 6:
                    raise ValueError("Incomplete checkpoints")
                for common in (False, True):
                    name = ("common_" if common else "")+arm
                    records[f"{c}-{name}"] = [policy.fit(p, [block], common=common) for p in checkpoints]
        folds.append(dict(x=x, xy=xy, fits=records))
    return folds


def decision(fold, c, key, x, y):
    if x <= 0:
        return False
    method, g = key
    if method == "continue":
        return True
    if method in ("x", "xy"):
        return fold[method] is None or (x if method == "x" else x+y) > fold[method]
    return policy.keep(fold["fits"][f"{c}-{method}"][g]["rule"], x, y)


def components(cases, kept):
    counts = Counter()
    for ((x, y, z), n), keep in zip(cases.items(), kept, strict=True):
        tried = x > 0
        if keep and not tried:
            raise ValueError("Continued without admission")
        counts["tried"] += n*tried
        counts["withdrawn"] += n*(tried and not keep)
        counts["reject_trial"] += n*(not tried)*max(0, y)
        counts["reject_final"] += n*(not tried)*max(0, z)
        counts["trial_harm"] += n*tried*max(0, -y)
        counts["false_accept"] += n*keep*max(0, -z)
        counts["false_rollback"] += n*(tried and not keep)*max(0, z)
    return counts


def changes(cases, target, control):
    """A decision difference of one, or up to two for a difference in differences."""
    out = Counter(changed=0, nonzero=0, saved=0, lost=0)
    for ((x, _, z), n), a, b in zip(cases.items(), target, control, strict=True):
        if a == b:
            continue
        run.check(x > 0, "Different admission")
        gain = (a-b)*z
        out["changed"] += n
        out["nonzero"] += n*bool(gain)
        out["saved"] += n*max(0, gain)
        out["lost"] += n*max(0, -gain)
    return out


def compare(cases, actions):
    for name, key in TESTS.items():
        main = "common_inherit" if name.startswith("common_") else "inherit"
        yield name, changes(cases, actions[main, 5], actions[key])

    def difference(suffix):
        return [i-j for i, j in zip(actions["inherit"+suffix, 5], actions["reset"+suffix, 5], strict=True)]
    yield "interaction", changes(cases, difference(""), difference("_state"))


def statistics(losses, n, changes_by_test, support):
    estimate = transfer.review.study.scoring._estimate
    means = {m: [fsum(v for row in paths.values() for v in row[g])/(6*n) for g in G]
             for m, paths in losses.items()}
    contrasts = {}
    for name, counts in changes_by_test.items():
        rows = []
        for c in map(str, CHAINS):
            if name == "interaction":
                terms = [(1, "reset", 5), (-1, "inherit", 5), (-1, "reset_state", 5),
                         (1, "inherit_state", 5)]
            else:
                main = "common_inherit" if name.startswith("common_") else "inherit"
                terms = [(1, *TESTS[name]), (-1, main, 5)]
            rows.append([fsum(k*losses[m][c][g][j] for k, m, g in terms) for j in range(n)])
        summary = estimate(rows)
        pp, se = summary["pp"], summary["se"]
        summary["adjusted"] = [pp-CRITICAL*se, pp+CRITICAL*se]
        run.check(abs(pp-(counts["saved"]-counts["lost"])/(6*n*N*200)) < 1e-12, "Accounting error")
        contrasts[name] = dict(summary, discordance=dict(counts))
    curve = means["inherit"]
    adjacent = [a-b for a, b in zip(curve, curve[1:])]
    enough = n >= 30 and all(sum(v[sign] > 0 for v in support) >= 10 for sign in ("positive", "negative"))
    useful = enough and all(contrasts[k]["adjusted"][0] > .01 for k in MARGIN)
    sustained = useful and min(adjacent[1:]) >= 0 and all(
        contrasts[k]["adjusted"][0] > 0 for k in ("late", "continue", "interaction"))
    return dict(means=means, adjacent=adjacent, contrasts=contrasts,
                criteria=dict(support=enough, useful=useful, sustained=sustained))


def assess(rows, bank, fits):
    trial._validate(rows)
    losses = {m: {str(c): [[] for _ in G] for c in CHAINS} for m in METHODS}
    details = {m: [Counter() for _ in G] for m in METHODS}
    discordance = {name: Counter() for name in (*TESTS, "interaction")}
    support = []
    for row in rows:
        halves = [Counter(), Counter()]
        for review in row["reviews"]:
            for group, cases in zip(halves, transfer.ordered(review, *bank), strict=True):
                group.update(cases)
        count = Counter(positive=0, negative=0, tied=0, refused=0)
        for cases in halves:
            run.check(cases.total() == N//2, "Incomplete evaluation")
            for (x, _, z), n in cases.items():
                key = "refused" if x <= 0 else "positive" if z > 0 else "negative" if z < 0 else "tied"
                count[key] += n
        support.append(dict(group=row["topic"], **count))
        for c in CHAINS:
            totals = Counter()
            for j, cases in enumerate(halves):
                fold = fits[1-j]
                actions, cache = {}, {}
                for m in METHODS:
                    for g in G:
                        key = m, g
                        choices = tuple(decision(fold, c, key, x, y) for x, y, _ in cases)
                        actions[key] = choices
                        if choices not in cache:
                            cache[choices] = components(cases, choices)
                        detail = cache[choices]
                        details[m][g].update(detail)
                        totals[key] += sum(detail[k] for k in trial.ERRORS)
                for name, diff in compare(cases, actions):
                    discordance[name].update(diff)
            for (m, g), amount in totals.items():
                losses[m][str(c)][g].append(amount/(N*200))
    n = len(rows)
    for m in METHODS:
        for g in G:
            same = details["continue"][0]
            for k in ("tried", "reject_trial", "reject_final", "trial_harm"):
                run.check(same[k] == details[m][g][k], "Different trial exposure")
            details[m][g]["opportunities"] = n*N*6
            details[m][g]["loss_pp"] = {k: details[m][g][k]/(n*N*6*200) for k in trial.ERRORS}
    return dict(losses=losses, components=details, support=support,
                **statistics(losses, n, discordance, support))
