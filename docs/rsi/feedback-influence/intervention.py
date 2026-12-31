"""One-decision interventions on frozen histories of title retrieval. No endpoint I/O."""
from functools import lru_cache
from pathlib import Path
import sys

import direct_credit

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "adaptive-audit"
TRANSFER = HERE.parent / "reference-linkage"
previous_path = sys.path[:]
try:
    sys.path[:0] = [str(SOURCE), str(TRANSFER)]
    import decision_tracks as tracks
    import method_order
finally:
    sys.path[:] = previous_path

data, walk = tracks.d, tracks.slow
p, need = data.p, data.need
ARMS = tracks.book.ARMS
PANELS = ("headings", "proteomics", "classes")
HISTORIES = (147, 10, 8)
PLACES = (1, 6, 6)
JOURNALS = (147, 20, 16)
VIEWS = ("full", "tied", "unflagged", "skip", "empty")
NATIVE = -1
FIELDS = ("panel", "position", "support", "arm", "draft", "turn", "authority",
          "previous_authority", "previous_keep", "previous_offer", "previous_restore",
          "previous_action", "previous_rank_keep", "previous_rank_offer", "previous_rank_restore",
          "keep", "offer", "restore", *VIEWS,
          *(f"{v}_{name}" for v in VIEWS for name in ("install_memory", "restore_memory")))


def direct(rule, past, visible):
    """Reinterpret earlier events with the current rule. Intervene on only the last one."""
    need(1 <= len(past) <= 4)
    prefix = p.relearn(rule, past[:-1])
    old, action, response = past[-1]
    tied = tuple(response[0] if score is not None else None for score in response)
    no_flag = p.after(old, prefix, response, action)
    without = tuple(rule.credit(dict(no_flag[i], e=0)) if i in no_flag else prefix[i-1]
                    for i in (1, 2))
    states = (p.relearn(rule, past),
              p.relearn(rule, (*past[:-1], (old, action, tied))),
              without, prefix, (0, 0))
    return tuple((p.choose(rule, visible, state), *state) for state in states)


@lru_cache(maxsize=256)
def exported(rule):
    return rule.export()


def independent(rule, past, visible):
    return direct_credit.evaluate(exported(rule), past, visible)


def checked_trace(reference, bank, j, offers, indexed, offset, arm, common):
    """Verify all 14 fields against the committed source or rotated transfer record."""
    mode = walk.Condition()
    rotated = method_order.rotate(reference, offset) if offset else reference
    current = 1 if common else None
    cases = walk.simulate(rotated, bank, "evaluate", j, offers, mode, common, current)
    label = (arm, "judge", 1, "aligned") if common else (arm, "native", 5, "aligned")
    ledger = indexed[tracks.KEYS.index(label), j].tolist()
    need(len(cases) == len(ledger) == 5)
    result = []
    for point, recorded in zip(cases, ledger, strict=True):
        values = list(point.step)
        if offset and common:
            for k in (1, 2, 3):
                if values[k] != -1:
                    values[k] = (values[k] + offset) % 6
        need(values == recorded)
        result.append(walk.Detail(walk.Step(*values), point.view))
    return result


def alternatives(part, offset, j, arm, version, family, trace, evaluator):
    """Every prefix belongs to the reference trajectory, including the previous action."""
    need(len(trace) == 5 and len(family) == 6)
    need(version == NATIVE or 0 <= version <= 5)
    past = []
    for idx, detail in enumerate(trace):
        step = detail.step
        if idx:
            last = trace[idx-1].step
            authority = step.authority if version == NATIVE else version
            branches = evaluator(family[authority], past, detail.view)
            if version in (NATIVE, 1):
                need(branches[0] == (step.action, *step[-2:]))
            need(branches[-1][1:] == (0, 0))
            need(all(step.methods()[choice] >= 0 for choice, _, _ in branches))
            if idx == 1:
                need(branches[3] == branches[4])
            if not trace[idx-1].view:
                need(len(set(branches[:4])) == 1)
            if not detail.view:
                need(all(choice == 0 for choice, _, _ in branches))
            row = (part, offset, j, arm, version, idx+1, authority, last.authority,
                   *last.methods(), last.action, *last[9:12], *step.methods(),
                   *(choice for choice, _, _ in branches),
                   *(m for _, a, b in branches for m in (a, b)))
            need(len(row) == len(FIELDS))
            yield row
        past.append((detail.view, step.action, step.subsequent()))


def histories(block, part, offers, reference, bank, indexed, evaluator):
    need(part in range(3) and len(indexed) == PLACES[part])
    arms = [offers[block, tag] for tag in ARMS]
    need(len(set(chain[0] for chain in arms)) == 1)
    families = [walk.programs(chain) for chain in arms]
    for offset, ledger in enumerate(indexed):
        for j in range(bank.n):
            path = checked_trace(reference, bank, j, arms[0], ledger, offset, ARMS[0], True)
            for a, family in enumerate(families):
                for v in range(6):
                    yield from alternatives(part, offset, j, a, v, family, path, evaluator)
                if offset == 0:
                    actual = checked_trace(reference, bank, j, arms[a], ledger, 0, ARMS[a], False)
                    yield from alternatives(part, 0, j, a, NATIVE, family, actual, evaluator)


def enumerated(n, part):
    """Number of rows per writer. Cyclic placements never multiply actual succession."""
    need(type(n) is int and n > 0 and part in range(3))
    return n * len(ARMS) * 4 * (6 * PLACES[part] + 1)
