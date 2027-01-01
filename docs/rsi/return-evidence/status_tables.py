"""Before grading, count legal opportunities, shared decisions, and departures from the initial vote."""
from collections import Counter, defaultdict
from itertools import combinations

from archive_client import need
import paired_edits as trial

ACTIONS = ("keep", "install", "return")
NAMES = trial.NAMES


def count_vote(tally, menu, vote):
    need(len(menu) == 3 and type(vote) is int and 0 <= vote < 3)
    need(menu[vote] is not None and menu[0] is not None)
    tally["turns"] += 1
    tally[ACTIONS[vote]] += 1
    tally["install_legal"] += int(menu[1] is not None)
    tally["return_legal"] += int(menu[2] is not None)


def drafts(actors):
    """A repeated submission remains eligible, even when it repeats a common offer."""
    common, assignments = actors[-2:]
    blocks = trial.first.blocks(common, assignments)
    rows = []
    for b, item in enumerate(blocks):
        for j, name in enumerate(NAMES):
            prior = []
            for turn, rule in enumerate(item.menu(j)):
                if turn == 0:
                    prior.append(rule)
                    continue
                def repeat(components):
                    if rule is None:
                        return None
                    return any(all(rule.export()[x] == candidate.export()[x] for x in components)
                               for candidate in prior)
                rows.append(dict(block=b, arm=name, turn=turn, submitted=turn in (2, 4), missing=rule is None,
                                 rank_repeat=repeat(("rank",)),
                                 reviewer_repeat=repeat(("install", "restore", "update", "probe")),
                                 repeat=repeat(trial.first.t.p.FIELDS)))
                if rule is not None:
                    prior.append(rule)
    need(len(rows) == 12 * 9 * 5)
    return rows


class Inventory:
    def __init__(self):
        self.actions = {name: defaultdict(Counter) for name in NAMES}
        self.changes = {f"{a}_{b}": Counter() for a, b in combinations(NAMES, 2)}
        self.cells = 0

    def add(self, record):
        self.cells += 1
        source = record["common"]
        menus = source["menus"]
        need(len(menus) == len(source["votes"]) == 5)
        chosen = {}
        for name, arm in record["edits"].items():
            counts = self.actions[name]
            legal = arm["judgment"]
            for turn, menu in enumerate(menus):
                for j, (full, blind) in enumerate(legal, 1):
                    for tag, act in (("J", full), ("Z", blind)):
                        counter = counts[tag + str(j)]
                        count_vote(counter, menu, act[turn])
                        counter["vs_initial"] += int(act[turn] != source["votes"][turn])
                        if turn in (0, 4):
                            counter[f"turn_{turn+1}_vs_initial"] += int(act[turn] != source["votes"][turn])
                    counts["J" + str(j)]["vs_masked"] += int(full[turn] != blind[turn])
                counts["J2"]["vs_first_edit"] += int(legal[0][0][turn] != legal[1][0][turn])
                step = arm["trace"][turn]
                move = arm["routes"]["native"][turn]
                need(move[0] == step[8] and move[1] == step[11])
                count_vote(counts["active"], step[1], move[0])
                count_vote(counts["review"], step[2], move[1])
                if turn < 4:
                    count_vote(counts["actionable_review"], step[2], move[1])
                else:
                    count_vote(counts["final_review"], step[2], move[1])
                counts["states"][f"after_{turn + 1}_rank_{move[2]}"] += 1
                counts["states"][f"after_{turn + 1}_review_{move[3]}"] += 1
                counts["states"][f"after_{turn + 1}_same"] += int(move[2] == move[3])
            chosen[name] = legal[1][0]
        for left, right in combinations(NAMES, 2):
            row = self.changes[f"{left}_{right}"]
            for t, (one, two) in enumerate(zip(chosen[left], chosen[right], strict=True)):
                row["turns"] += 1
                row["changed"] += int(one != two)
                row["turn_" + str(t+1)] += int(one != two)
                if one != two:
                    row[ACTIONS[one] + "_to_" + ACTIONS[two]] += 1
                    flags = [source["picks"][menus[t][k]] for k in (one, two)]
                    row["different_list"] += int(flags[0] != flags[1])

    def summary(self):
        need(self.cells > 0)
        for counts in self.actions.values():
            for key in ("J1", "J2", "Z1", "Z2", "active", "review", "actionable_review", "final_review"):
                row = counts[key]
                need(row["turns"] == self.cells * {"actionable_review": 4, "final_review": 1}.get(key, 5))
                need(row["turns"] == sum(row[k] for k in ACTIONS))
                need(row["return"] <= row["return_legal"] and row["install"] <= row["install_legal"])
            need(counts["J2"]["install_legal"] == self.cells * 5)
        need(all(v["turns"] == 5 * self.cells and v["changed"] >= v["different_list"]
                 for v in self.changes.values()))
        return dict(cells=self.cells, actions=self.actions, differences=self.changes)
