"""Decision errors with legal denominators, scored only after all paths are frozen."""
from collections import Counter
from dataclasses import dataclass
from literature_http import need
import edit_choices as frozen
from edit_contrasts import ARMS, ALL, FINAL, REFERENCE, TESTS, precision

LABELS = ("keep", "install", "return")


def hits(masks, y):
    need(type(y) is int and 0 <= y <= ALL)
    return tuple(None if v is None else (v & y).bit_count() for v in masks)


def candidates(values, slots):
    return tuple(None if n is None else values[n] for n in slots)


@dataclass(frozen=True, slots=True)
class Decision:
    action: int
    values: tuple

    def __post_init__(self):
        need(type(self.action) is int and self.action in (0, 1, 2))
        need(type(self.values) is tuple and len(self.values) == 3)
        need(self.values[0] is not None and self.values[self.action] is not None)
        need(all(x is None or type(x) is int and 0 <= x <= 16 for x in self.values))

    @property
    def chosen(self):
        return self.values[self.action]

    @property
    def regret(self):
        return max(x for x in self.values if x is not None) - self.chosen

    @property
    def error(self):
        if not self.regret:
            return "optimal"
        if self.action == 0:
            return "missed"
        if self.chosen >= self.values[0]:
            return "other"
        return "harmful_install" if self.action == 1 else "harmful_return"

    def counts(self):
        y = self.values
        available = [z for z in y if z is not None]
        return Counter(turns=1, chosen_hits=self.chosen, best_hits=max(available),
                       keep_hits=y[0], regret=self.regret, empty=int(max(available) == 0),
                       flat=int(len(set(available)) == 1), installations_available=int(y[1] is not None),
                       returns_available=int(y[2] is not None), keep_dominated=int(y[0] < max(available)),
                       installation_loss_possible=int(y[1] is not None and y[1] < y[0]),
                       return_loss_possible=int(y[2] is not None and y[2] < y[0]),
                       **{LABELS[self.action]: 1, self.error: 1})


def held(common, decisions, y=None):
    truth = hits(common["picks"], y) if y is not None else None
    return tuple(Decision(q, candidates(truth, menu) if truth is not None else tuple(late))
                 for q, menu, late in zip(decisions, common["menus"], common["delayed"], strict=True))


def summarize(choices):
    totals = Counter()
    for x in choices:
        totals.update(x.counts())
    need(totals["turns"] == sum(totals[q] for q in LABELS))
    need(totals["turns"] == sum(totals[q] for q in (*frozen.c.ERRORS, "optimal", "other")))
    need(totals["regret"] == totals["best_hits"] - totals["chosen_hits"])
    return totals


def actions(common, arm, y=None):
    """For an authority choice use only the next identical ranking menu."""
    truth = hits(frozen.actual_picks(common["picks"], arm["offers"]), y) if y is not None else None
    rank, review = [], []
    need(len(arm["trace"]) == 5 and len(arm["next_choice"]) == 4)
    for j, row in enumerate(arm["trace"]):
        need(row[0] == j + 1)
        options = candidates(truth, row[1]) if truth is not None else tuple(row[9])
        rank.append(Decision(row[8], options))
        if j:
            voted = arm["next_choice"][j - 1]
            back = arm["trace"][j - 1]
            move = back[11]
            need(voted[move] == row[8])
            need(all((x is None) == (v is None) for x, v in zip(back[2], voted, strict=True)))
            review.append(Decision(move, candidates(options, voted)))
    return tuple(rank), tuple(review)


def compare(old, new):
    result = Counter()
    for before, after in zip(old, new, strict=True):
        need(before.values == after.values)
        direction = "better" if before.chosen < after.chosen else "worse" if before.chosen > after.chosen else "tied"
        result.update(dict(total=1, different=int(before.action != after.action),
                           change=after.chosen - before.chosen,
                           repaired=int(before.regret > 0 and not after.regret),
                           introduced=int(before.regret == 0 and after.regret > 0)))
        result[direction] += 1
        result[before.error + "_to_" + after.error] += 1
    return result


def score(panel, flags):
    paths = frozen.paths(panel)
    errors, summary, change = {}, {}, {}
    common = panel["common"]
    target = {}
    for name in ARMS:
        entry = panel["edits"][name]
        tables = {}
        for label, outcome in (("delayed", None), ("target", flags)):
            moves, reviews = actions(common, entry, outcome)
            tables[label + "_active"] = summarize(moves)
            tables[label + "_authority"] = summarize(reviews)
            for time, both in enumerate(entry["judgment"], 1):
                for metric, choices in zip(("J", "Z"), both, strict=True):
                    items = held(common, choices, outcome)
                    tables[label + "_" + metric + str(time)] = summarize(items)
                    if label == "target" and metric == "J":
                        target[name, time] = items
            if outcome is not None:
                need(moves[-1].chosen == (paths[name]["N"][0] & flags).bit_count())
        errors[name] = {key: tables["target_J2"][key] for key in frozen.c.ERRORS}
        summary[name] = tables
        change[name + "_within"] = compare(target[name, 1], target[name, 2])
    for ref in REFERENCE:
        change[ref + "_to_final"] = compare(target[ref, 2], target[FINAL, 2])
    values = precision(paths, flags, errors)
    for name in ARMS:
        for key in ("J1", "J2", "Z1", "Z2"):
            need(values[name][key] == summary[name]["target_" + key]["chosen_hits"])
    return dict(values=values, errors=summary, changes=change, contrasts=[t.apply(values) for t in TESTS])
