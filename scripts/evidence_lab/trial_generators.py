"""Descriptive generator and feedback checks after freezing the trial histories.

The common search rescores only the five candidates from a recorded generator.
It never changes a logged proposal or later state. Each external review has
the same number of comparisons, so integer totals give the group-weighted mean.
"""
from __future__ import annotations

from collections import Counter
from itertools import permutations

from scripts.evidence_lab import run_trial_learning as run, trial_transfer as transfer


policy = run.policy
STAGES = ("g0", "seed", "common", "actual", "retained")
PAIRS = (("g0", "seed"), ("seed", "common"), ("common", "actual"),
         ("actual", "retained"), ("g0", "common"), ("g0", "actual"), ("g0", "retained"))
CHANGES = ("action_changes", "trial_changes", "continue_changes", "nonzero_changes")


class _Direct:
    """Cache action signatures on observed direct decisions, retaining multiplicity."""

    def __init__(self, rows):
        transfer._validate(rows)
        histogram = Counter()
        for row in rows:
            for review in row["reviews"]:
                for i in (0, 3, 6):
                    pools = review[i:i+3]
                    for j in range(1, 16):
                        histogram.update(permutations(p[j]-p[0] for p in pools))
        self.cases = tuple((*case, n) for case, n in sorted(histogram.items()))
        self.n = histogram.total()
        self.cache = {}

    def profile(self, rule):
        key = transfer._rule(rule)
        if key not in self.cache:
            labels = {"reject": 0, "rollback": 1, "accept": 2}
            codes = bytearray()
            loss = 0
            for x, y, z, n in self.cases:
                action, costs = policy.outcomes(rule, x, y, z)
                codes.append(labels[action])
                loss += n*sum(costs)
            self.cache[key] = loss, bytes(codes)
        return self.cache[key]

    def compare(self, left, right):
        trial = final = action = nonzero = 0
        for (_, y, z, n), a, b in zip(self.cases, left[1], right[1], strict=True):
            if a == b:
                continue
            action += n
            db = (b > 0)-(a > 0)
            dc = (b == 2)-(a == 2)
            trial += n*bool(db)
            final += n*bool(dc)
            nonzero += n*bool(db*y + dc*z)
        return dict(action_changes=action, trial_changes=trial, continue_changes=final,
                    nonzero_changes=nonzero)


def _slot(row, training, panel):
    """Hold the first three blocks fixed. Only the common diagnostic is refit."""
    start = policy.START
    if row["error"]:
        # This failure convention applies to the four diagnostic stages only.
        # Actual paths in the primary experiment retain their own parents.
        seed = common = actual = retained = start
        candidates = []
        common_step = actual_step = None
    else:
        program = row["generator"]
        seed = program["seed"]
        common, search = policy.propose(program, training)
        candidates = search["candidates"]
        common_step, actual_step = search["step"], row["search"]["step"]
        actual, retained = row["proposal"], row["after"]
        if (row["search"]["candidates"] != candidates
                or actual != candidates[policy.STEPS.index(actual_step)]):
            raise ValueError("Logged proposal disagrees with generator")
    stages = dict(g0=start, seed=seed, common=common, actual=actual, retained=retained)
    profiles = {k: panel.profile(v) for k, v in stages.items()}
    return dict(error=row["error"], common_step=common_step, actual_step=actual_step,
                unique_parameters=len({transfer._rule(candidate) for candidate in candidates}),
                unique_actions=len({panel.profile(candidate)[1] for candidate in candidates}),
                numerators={k: v[0] for k, v in profiles.items()},
                changes={a+"_to_"+b: panel.compare(profiles[a], profiles[b]) for a, b in PAIRS})


def _summarize(items, n):
    opportunities = len(items)*n
    numerators = {k: sum(v["numerators"][k] for v in items) for k in STAGES}
    comparisons = {}
    for a, b in PAIRS:
        name = a+"_to_"+b
        counts = {k: sum(v["changes"][name][k] for v in items) for k in CHANGES}
        comparisons[name] = dict(gain_pp=(numerators[a]-numerators[b])/(200*opportunities), **counts)
    return dict(slots=len(items), failures=sum(bool(v["error"]) for v in items),
                opportunities=opportunities,
                unique_parameters=sum(v["unique_parameters"] for v in items),
                unique_actions=sum(v["unique_actions"] for v in items),
                loss_pp={k: v/(200*opportunities) for k, v in numerators.items()},
                comparisons=comparisons)


def _exposure(arm, chain, prefix, observed):
    """Audit the memory shown before one request, counting prior displays.

    The visible action sequence can contradict itself even if a later action
    restores the reported incumbent. Reconstruct from G0 with the displayed
    actions, tracking both internal discrepancies and the final state.
    """
    result = dict(prompts=1, with_history=0, prior_events=0, xyz_changes=0,
                  action_changes=0, cost_changes=0, successor_changes=0,
                  inconsistent_steps=0, incumbent_conflicts=0, inconsistent_prompts=0,
                  b_cases=0, c_cases=0, b_action_changes=0, c_action_changes=0,
                  b_cost_changes=0, c_cost_changes=0, changed_cell_prompts=0)
    shown = policy.memory(arm, chain, prefix, observed)
    if not shown:
        return result
    result["with_history"] = 1
    visible = policy.START
    for entry, display in zip(prefix, shown["upgrades"], strict=True):
        if entry["error"]:
            continue
        result["prior_events"] += 1
        result["xyz_changes"] += int(tuple(display["xyz"]) != tuple(entry["gains"]))
        result["action_changes"] += int(display["action"] != entry["action"])
        result["cost_changes"] += int(tuple(display["costs"]) != tuple(entry["costs"]))
        implied = entry["proposal"] if display["action"] == "accept" else entry["before"]
        result["successor_changes"] += int(implied != entry["after"])
        action, costs = policy.outcomes(visible, *display["xyz"])
        result["inconsistent_steps"] += int(action != display["action"] or costs != display["costs"])
        if display["action"] == "accept":
            visible = display["proposal"]
    result["incumbent_conflicts"] = int(visible != prefix[-1]["after"])
    result["inconsistent_prompts"] = int(bool(result["inconsistent_steps"]
                                               or result["incumbent_conflicts"]))

    # Keep the exact evidence (including any rotations). Change only the
    # assignment from the round-start rule to the B or C incumbent.
    delta = Counter()
    for b, block in enumerate(observed):
        if b % 3 == 0:
            continue
        event = prefix[b//3]
        phase = "b" if b % 3 == 1 else "c"
        before = event["before"]
        active = event.get("during", before) if b % 3 == 1 else event["after"]
        for i, cases in enumerate(block):
            result[phase+"_cases"] += len(cases)
            if before == active:
                continue
            if arm == "shuffled":
                cases = policy.shuffled(cases, f"trial|{chain}|{b}|{i}")
            for x, y, z in cases:
                old, old_cost = policy.outcomes(before, x, y, z)
                new, new_cost = policy.outcomes(active, x, y, z)
                result[phase+"_action_changes"] += int(old != new)
                result[phase+"_cost_changes"] += int(old_cost != new_cost)
                if old_cost != new_cost:
                    cell = policy.rules.cell(x, y)
                    for j, (u, v) in enumerate(zip(old_cost, new_cost, strict=True)):
                        delta[cell, j] += v-u
    result["changed_cell_prompts"] = int(any(delta.values()))
    return result


def analyse(ledger, materials, rows):
    """Evaluate search and prompt fidelity from a sealed development ledger.

    Inputs are run.collect(), the materials from run.design(), and the ordered
    numeric external rows. No receipt collection or external fitting occurs.
    """
    histories = ledger["histories"]
    transfer._paths(histories)
    panel = _Direct(rows)
    slots, arms, exposure = {}, {}, {}
    for arm in policy.ARMS:
        arms[arm], exposure[arm] = [], []
        for g in run.STEPS:
            items, counts = [], Counter()
            for c in run.CHAINS:
                observed, blocks = materials[c]
                if len(observed) != 15 or len(blocks) != 15:
                    raise ValueError("Expected 15 development blocks")
                path = histories[f"{c}-{arm}"]
                row = path[g-1]
                slot = row["slot"]
                if slot not in slots:
                    item = _slot(row, blocks[:3], panel)
                    slots[slot] = dict(chain=c, generation=g, **item)
                elif g != 1 or row != histories[f"{c}-record"][0]:
                    raise ValueError("Inconsistent linked first request")
                items.append(slots[slot])
                counts.update(_exposure(arm, c, path[:g-1], observed[:3*(g-1)]))
            arms[arm].append(dict(generation=g, **_summarize(items, panel.n)))
            exposure[arm].append(dict(generation=g, **counts))
    physical = {}
    for name, item in slots.items():
        detail = _summarize([item], panel.n)
        physical[name] = dict(chain=item["chain"], generation=item["generation"], error=item["error"],
                              common_step=item["common_step"], actual_step=item["actual_step"], **detail)
    return dict(arms=arms, slots=physical, exposure=exposure,
                scope="Descriptive transfer of frozen generators on direct ranking decisions. "
                      "G0 is the common reference. The common fit uses each path's first three "
                      "blocks even for G1, where this is strictly retrospective. Actual proposals "
                      "and retained states come from the original paths. Failed diagnostic slots "
                      "use G0 at every stage. Distinct candidates are counted within each request. "
                      "History counts include repeated displays. No causal effect is identified.")
