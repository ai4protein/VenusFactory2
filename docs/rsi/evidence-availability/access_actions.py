"""Describe decisions without treating repeated choices as independent journals."""
from collections import Counter, defaultdict
import csv
from io import StringIO
from itertools import product

from availability import need
from access_score import NAMES, Trial, direction

OPTIONS = ("keep", "install", "return")
ACTION = (*OPTIONS, "offered_install", "offered_return", "beneficial_install", "harmful_install",
          "beneficial_return", "harmful_return", "wrong_install", "false_refusal", "wrong_return",
          "missed_return", "has_change", "strict_regret")
CHOICES = ("n", *ACTION, "cost", "gain", "regret", "best_change",
           "gain_install", "gain_return", "cost_keep", "cost_install", "cost_return",
           "regret_keep", "regret_install", "regret_return")
DIFFERENCES = ("n", "same_action", "improved", "worsened", "different_tie", "corrected", "introduced",
               "both_wrong", "both_best", "gain", "improvement", "loss")
BANDS = ("harm", "small", "help")
CROSS = tuple(a+"_"+b for a, b in product(BANDS, repeat=2))
OUTLOOK = ("n", *CROSS, "next_gain", "final_gain")
DIMS = ("arm", "generation", "version", "turn")


def report(header, rows):
    f = StringIO()
    out = csv.writer(f, lineterminator="\n")
    out.writerow(header)
    for row in rows:
        need(len(row) == len(header))
        out.writerow(row)
    return f.getvalue().encode("ascii")


def result(trial):
    action = trial.choice
    name = OPTIONS[action]
    margins = trial.comparisons()
    chosen = dict(n=1, cost=trial.realized, gain=trial.gain, regret=trial.regret,
                  best_change=max(margins.values(), default=0))
    chosen.update({name: 1, "cost_"+name: trial.realized, "regret_"+name: trial.regret})
    if margins:
        chosen["has_change"] = 1
    if trial.regret:
        chosen["strict_regret"] = 1
    for i, difference in margins.items():
        d = direction(difference)
        tag = OPTIONS[i]
        chosen["offered_"+tag] = 1
        if action == i:
            chosen["gain_"+tag] = difference
        if d < 0:
            chosen["harmful_"+tag] = 1
            if action == i:
                chosen["wrong_"+tag] = 1
        if d > 0:
            chosen["beneficial_"+tag] = 1
            if not action:
                chosen["false_refusal" if i == 1 else "missed_return"] = 1
    return chosen


def contrast(original, control):
    need(original.loss == control.loss)
    change = control.realized-original.realized
    if original.choice == control.choice:
        outcome = "same_action"
    elif change == 0:
        outcome = "different_tie"
    else:
        outcome = "improved" if change > 0 else "worsened"
    if original.regret and control.regret:
        error = "both_wrong"
    elif original.regret:
        error = "introduced"
    elif control.regret:
        error = "corrected"
    else:
        error = "both_best"
    return dict(n=1, gain=change, improvement=max(change, 0), loss=max(-change, 0), **{outcome: 1, error: 1})


def outlook(now, later):
    need(now.choice == later.choice and now.comparisons().keys() == later.comparisons().keys())
    for i, x in now.comparisons().items():
        y = later.comparisons()[i]
        label = BANDS[direction(x)+1]+"_"+BANDS[direction(y)+1]
        yield OPTIONS[i], i == now.choice, dict(n=1, next_gain=x, final_gain=y, **{label: 1})


class Summary:
    def __init__(self):
        self.choices = defaultdict(Counter)
        self.journals = defaultdict(lambda: defaultdict(set))
        self.edits = defaultdict(Counter)
        self.time = defaultdict(Counter)

    def note(self, index, trials, previous):
        journal, block, arm, g = index[:4]
        need(set(trials) == set(NAMES) | ({"terminal"} if g == 5 else set()))
        for label, path in trials.items():
            need(len(path) == 4)
            for turn, item in enumerate(path, 1):
                need(type(item) is Trial)
                row = result(item)
                for i in (0, turn):
                    group = arm, g, label, i
                    self.choices[group].update(row)
                    for action in ACTION:
                        if action in row:
                            self.journals[group][action].add(journal)
        menus = trials["common"]
        comparisons = {k: trials[k] for k in ("common_no_credit", "common_no_outcomes")}
        if g > 1:
            comparisons["previous"] = previous[block, arm, g-1]
        if g in (3, 5):
            comparisons["first"] = previous[block, arm, 1]
        if g == 5:
            comparisons["third"] = previous[block, arm, 3]
        previous[block, arm, g] = menus
        for label, control in comparisons.items():
            for i, (a, b) in enumerate(zip(menus, control, strict=True), 1):
                pair = contrast(a, b)
                for position in (0, i):
                    self.edits[arm, g, label, position].update(pair)
        if g == 5:
            for i, pair in enumerate(zip(trials["active"], trials["terminal"], strict=True), 1):
                for option, acted, outcome in outlook(*pair):
                    for category in ("available", "enacted"):
                        self.time[arm, i, option, category].update(outcome if acted or category == "available" else {})

    def emit(self, groups):
        action_rows, transitions, branches = [], [], []
        for key, row in sorted(self.choices.items()):
            need(set(row) <= set(CHOICES) and row["n"] == 12*groups*(4 if key[3] == 0 else 1))
            need(sum(row[k] for k in OPTIONS) == row["n"] and row["gain_install"]+row["gain_return"] == row["gain"])
            need(sum(row["cost_"+k] for k in OPTIONS) == row["cost"])
            need(sum(row["regret_"+k] for k in OPTIONS) == row["regret"])
            action_rows.append((*key, *(row[k] for k in CHOICES), *(len(self.journals[key][k]) for k in ACTION)))
        for key, d in sorted(self.edits.items()):
            need(set(d) <= set(DIFFERENCES) and d["gain"] == d["improvement"]-d["loss"])
            need(sum(d[k] for k in DIFFERENCES[1:5]) == sum(d[k] for k in DIFFERENCES[5:9]) == d["n"])
            transitions.append((*key, *(d[k] for k in DIFFERENCES)))
        for arm in ("paired", "displaced", "withheld"):
            for i, option, status in product(range(1, 5), OPTIONS[1:], ("available", "enacted")):
                row = self.time[arm, i, option, status]
                need(set(row) <= set(OUTLOOK) and row["n"] == sum(row[k] for k in CROSS))
                totals = self.choices[arm, 5, "active", i]
                need(row["n"] == totals[option if status == "enacted" else "offered_"+option])
                if i == 4:
                    need(row["next_gain"] == row["final_gain"])
                    need(sum(row[s+"_"+s] for s in BANDS) == row["n"])
                branches.append((arm, i, option, status, *(row[k] for k in OUTLOOK)))
        return dict(actions=report((*DIMS, *CHOICES, *("groups_"+k for k in ACTION)), action_rows),
                    changes=report((*DIMS, *DIFFERENCES), transitions),
                    horizons=report(("arm", "turn", "option", "subset", *OUTLOOK), branches))
