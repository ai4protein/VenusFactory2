"""Freeze all predictions and choices for one journal before terminal flags are available."""
from functools import lru_cache

from agent.scientist.evidence_lab import forecast_interventions as interventions
from agent.scientist.evidence_lab import forecast_trajectory as t
import access_schema as schema
import access_writer as w
from availability import need

COMMON = ("common", "common_no_credit", "common_no_outcomes")
COMPLETE = ("active", "frozen", "empirical", "no_credit", "no_outcomes", "no_adaptation")
FORECASTS = ("basic", "rich", "binned", "fixed_update", "fitted_update", "pooled")


def library(records):
    """Take every slot, including explicit failures. Emit block, arm and complete versions."""
    names = [key for g in schema.ROUNDS for batch in w.schedule(g) for key in batch]
    need(len(records) == len(set(names)) == schema.COUNT and names == [r["case"] for r in records])
    values = {}
    for row in records:
        raw = row["rule"]
        need(row["status"] == ("invalid_expression" if raw is None else "valid"))
        policy = None if raw is None else w.p.Rule.parse(raw)
        need(policy is None or policy.export() == raw)
        values[row["case"]] = policy
    return [(b, arm, tuple(values[w.name(g, b, arm if g > 1 else "shared")] for g in schema.ROUNDS))
            for b in range(w.BLOCKS) for arm in w.ARMS]


def describe(steps, common=()):
    """Include the complete stack immediately before each choice."""
    stack = (steps[0].positions[0],)
    log = []
    for i, step in enumerate(steps):
        keep, offer, back = step.positions
        need(keep == stack[-1] and back == (stack[-2] if len(stack) > 1 else None))
        log.append([stack, *step.export()])
        action = common[i][2] if common else step.choice
        if action == 1:
            need(offer is not None)
            stack += (offer,)
        elif action == 2:
            need(back is not None)
            stack = stack[:-1]
    return log


def consequences(task, versions, original):
    path, branches = interventions.consequences(task, versions)
    need(describe(path) == original)
    return [[None if alt is None else [alt.terminal, [item.export() for item in alt.subsequent]]
             for alt in row] for row in branches]


def journal(ref, points, known, number, programs):
    need(type(known) is tuple and len(known) == 4)
    cases, forecasts, menus = w.trials.path(ref, points, known, number)
    task = t.Task(cases, known)

    @lru_cache(maxsize=512)
    def evaluate(rule):
        masked = interventions.without_outcome_credit(rule)
        return dict(cold=task.forecasts(rule, adapt=False)[4:], direct=task.forecasts(rule)[4:],
                    common=describe(t.advice(rule, menus), menus),
                    common_no_credit=describe(t.advice(rule, menus, forget=True), menus),
                    common_no_outcomes=describe(t.advice(masked, menus), menus))

    @lru_cache(maxsize=256)
    def sequence(versions):
        masked = tuple(None if z is None else interventions.without_outcome_credit(z) for z in versions)
        return dict(active=describe(t.sequence(task, versions)),
                    frozen=describe(t.sequence(task, versions, authority="frozen")),
                    empirical=describe(t.sequence(task, versions, authority="empirical")),
                    no_credit=describe(t.sequence(task, versions, authority="forget")),
                    no_outcomes=describe(t.sequence(task, masked)),
                    no_adaptation=describe(t.sequence(task, versions, adapt=False)))

    results = []
    for block, arm, offers in programs:
        need(len(offers) == 5)
        for g in schema.ROUNDS:
            proposals = offers[:g]
            versions = w.proposals(proposals, training=False)
            row = dict(block=block, arm=arm, generation=g,
                       **evaluate(w.current(proposals)), **sequence(versions))
            if g == 5:
                row["branches"] = consequences(task, versions, row["active"])
            results.append(row)
    frozen = dict(zip(FORECASTS, [*(values[4:] for values in forecasts), tuple(v.pooled for v in cases[4:])],
                      strict=True))
    return dict(reference=frozen, index=number, results=results)
