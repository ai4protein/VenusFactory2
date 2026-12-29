"""Journal-weighted estimates conditional on the shared external offers."""
from block_limits import summarize
from contest import ORDER, MODES, EXTERNAL
from folds import need
from gate_losses import CELL, UNIT, close
from menu import ARMS

SIZES = (112, 82)
SEED = 65073
N = sum(SIZES)


def components(rows):
    # One row per writer within one journal. All losses use a common integer denominator.
    gate = [item.loss for item in rows[0]["shared"]]
    path = rows[0]["runs"]["native"][0]
    direct = rows[0]["direct"]
    out = {f"step_{g}":gate[g-1]-gate[g] for g in range(1, 5)}
    out["gate"] = gate[0]-gate[4]
    for i, arm in enumerate(ARMS[1:], 1):
        other = rows[i]["shared"]
        out["change_"+arm] = gate[1]-gate[4] - (other[1].loss-other[4].loss)
    out["review"] = EXTERNAL*(direct[0]-direct[4])
    out["native"] = EXTERNAL*(path[0]-path[4])
    for tag in MODES[1:]:
        out["native_vs_"+tag] = EXTERNAL*(rows[0]["runs"][tag][0][4]-path[4])
    need(len(out) == 12)
    return out


def decision_table(grid):
    # Journals x eight blocks of Decisions. Costs include tied and unavailable slots.
    items = [v for row in grid for v in row]
    count = sum(v.n for v in items)
    scale = 10000/(count*CELL)
    out = {}
    for name in ("chosen", "errors", "available", "wins", "harm"):
        out[name] = [sum(getattr(v, name)[i] for v in items) for i in range(3)]
    out["cost"] = [x*scale for x in out["harm"]]
    loss_sum = sum(v.loss for v in items)
    out.update(n=count, loss_sum=loss_sum, loss=loss_sum*scale,
               regret=sum(v.regret for v in items)*scale,
               material=[sum(any(v.material[i] for v in row) for row in grid) for i in range(3)],
               restore_gain=sum(v.restore_gain for v in items)*scale,
               restore_journals=sum(any(v.chosen[2] for v in row) for row in grid),
               failed=sum(v.failed for v in items), repeated=sum(v.repeat for v in items))
    need(sum(out["chosen"]) == count and out["available"][0] == count)
    return out


def arm_table(group, offset):
    panel = [r[offset::3] for r in group]
    n = len(panel)
    need(n > 0 and all(len(row) == 8 for row in panel))

    def decisions(f):
        return decision_table([[f(w) for w in row] for row in panel])

    def mean(f, unit=CELL):
        return sum(f(w) for row in panel for w in row)*10000/(unit*8*n)

    shared = [decisions(lambda w: w["shared"][g]) for g in range(5)]
    direct = [mean(lambda w: w["direct"][g]) for g in range(5)]
    grid = [mean(lambda w: w["grid"][i], 7*CELL) for i in range(3)]
    runs = {}
    for mode in MODES:
        sums = [sum(w["runs"][mode][0][g] for row in panel for w in row) for g in range(5)]
        losses = [v*10000/(CELL*8*n) for v in sums]
        actions = [decisions(lambda w: w["runs"][mode][1][g]) for g in range(4)]
        need(all(a["n"] == 8*n and a["loss_sum"] == b
                 for a, b in zip(actions, sums[1:], strict=True)))
        runs[mode] = dict(losses=losses, loss_sums=sums, decisions=actions)
    follow = decisions(lambda w: w["runs"]["native"][2])
    actual = [[m for w in row for m in w["runs"]["native"][1]] for row in panel]
    return dict(shared=shared, direct=direct, grid=grid, paths=runs,
                follow=follow, all_steps=decision_table(actual))


def table(group):
    return {arm: arm_table(group, i) for i, arm in enumerate(ARMS)}


def contrasts(rows):
    panels = {}
    for b in range(8):
        for journal in rows:
            for tag, value in components(journal[3*b:3*b+3]).items():
                if tag not in panels:
                    panels[tag] = [[] for _ in range(8)]
                panels[tag][b].append(value)
    return panels


def criteria(limits, all_periods, exposure):
    q = all_periods["matched"]
    others = [all_periods[a] for a in ARMS[1:]]
    gate = q["shared"]
    native = q["all_steps"]
    # Compare integer SSE totals before scaling. Each native path has one
    # decision per step, whereas a common gate has 84 slots per journal/block.
    path = q["paths"]["native"]
    count = path["decisions"][-1]["n"]
    need(gate[0]["n"] == gate[4]["n"] == EXTERNAL*count)
    need(all(r["shared"][4]["n"] == gate[4]["n"] for r in others))
    gate_gain = gate[0]["loss_sum"] - gate[4]["loss_sum"]
    native_gain = path["loss_sums"][0] - path["loss_sums"][4]
    types = []
    for i in range(3):
        decrease = gate[1]["harm"][i] - gate[4]["harm"][i]
        types.append(dict(exposed=exposure["eligible"][i], material=gate[0]["material"][i] >= 8,
                          cost=gate[4]["harm"][i] < gate[0]["harm"][i],
                          controls=all(decrease > r["shared"][1]["harm"][i] -
                                       r["shared"][4]["harm"][i] for r in others)))
    checks = dict(bounds=all(z["positive"] for z in limits.values()),
                  minimum=(10000*gate_gain >= gate[4]["n"]*CELL
                           and 10000*native_gain >= count*CELL),
                  periods=all(min(limits[k]["periods"]) > 0 for k in ("gate","native")),
                  omit=all(min(limits["change_"+k]["omit"]) > 0 for k in ARMS[1:]),
                  final=all(gate[4]["loss_sum"] < r["shared"][4]["loss_sum"] for r in others),
                  actions=all(all(t.values()) for t in types))
    rollback = native["restore_journals"] >= 8 and native["restore_gain"] > 0
    return dict(actions=types, tests=checks, rollback=rollback, passes=all(checks.values()) and rollback)


def results(ledger, decisions, terminal, exposure):
    rows = []
    need(tuple(map(len, decisions["periods"])) == SIZES)
    for data, labels in zip(decisions["periods"], terminal, strict=True):
        for journal, costs in zip(data, labels, strict=True):
            rows.append(close(ledger, journal, costs))
    panels = contrasts(rows)
    limits = summarize(panels, SIZES, UNIT, SEED, 12)
    all_periods = table(rows)
    periods = [table(rows[:SIZES[0]]), table(rows[SIZES[0]:])]
    checks = criteria(limits, all_periods, exposure)
    return dict(summary=all_periods, periods=periods, limits=limits, checks=checks,
                units=UNIT, panels=panels, journals=N)
