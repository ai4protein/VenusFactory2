"""Secondary summaries of action types, mistakes and changes in error class."""
from collections import Counter, defaultdict
from itertools import combinations

from decision_trace import need
from paired_comparisons import KEYS, RESTARTS
from wave_summary import ARMS, apply


def grade(choice, values):
    observed = tuple(z for z in values if z is not None)
    need(choice in range(3) and len(values) == 3 and values[choice] is not None and values[0] is not None)
    best = max(observed)
    earned = values[choice]
    gap = best - earned
    if not gap:
        label = "optimal"
    elif choice == 0:
        label = "missed"
    else:
        label = ("bad_" if earned < values[0] else "inferior_") + ("install" if choice == 1 else "return")
    return label, gap, earned - values[0]


def common(dest, choice, values, ballots=None):
    present = [x for x in values if x is not None]
    label, gap, gain = grade(choice, values)
    dest["n"] += 1
    dest[("keep", "install", "return")[choice]] += 1
    dest["install_open"] += int(values[1] is not None)
    dest["return_open"] += int(values[2] is not None)
    dest["above"] += sum(x > values[0] for x in present)
    dest["below"] += sum(x < values[0] for x in present)
    dest["no_alternative"] += int(len(present) == 1)
    dest["equal"] += int(len(present) > 1 and min(present) == max(present))
    dest[label] += 1
    dest["shortfall"] += gap
    dest["hit_change"] += gain
    dest["positive"] += int(gain > 0)
    dest["negative"] += int(gain < 0)
    dest["zero"] += int(gain == 0)
    if ballots is not None:
        available = [b for b in ballots if b is not None]
        need(len(present) == len(available) and ballots[choice] is not None)
        dest["eligible"] += len(available)
        pairs = tuple(combinations(available, 2))
        dest["vote_pairs"] += len(pairs)
        dest["agree_pairs"] += sum(a == b for a, b in pairs)
        dest["agree_all"] += int(bool(pairs) and len(set(available)) == 1)
        dest["changed_action"] += int(ballots[0] != ballots[choice])
        dest["changed_hits"] += int(gain != 0)
        dest["different_vote_flat_hits"] += int(len(set(available)) > 1 and min(present) == max(present))
    return label


def review_decisions(paths, menu, series):
    episode = paths.episodes[menu]
    prefix = ()
    for step, nxt in zip(series[:-1], series[1:], strict=True):
        prefix += (step.ranks,)
        choices = []
        for idx in step.reviewers:
            if idx is None:
                choices.append(None)
            else:
                reviewer = episode.menu[idx]
                current = episode.past(reviewer, prefix + (nxt.ranks,), False)[1]
                choices.append(current[-1].choice)
        need(choices[step.transfer] == nxt.action)
        yield step, nxt, tuple(choices)


def distribution(paths, menu, chosen):
    return tuple(paths.options[menu][r.ranks[r.action]] for r in chosen)


def changes(paths, tally):
    """No target labels. Mode, source of the rule, revision, and menu all remain explicit."""
    for k, mode in zip(KEYS, RESTARTS, strict=True):
        for source, name in enumerate(ARMS):
            base = paths.block.effective(source, 1)
            for m, label in enumerate(ARMS):
                anchor = paths.run(m, mode, base)
                baseline = distribution(paths, m, anchor)
                for g in range(6):
                    new = paths.run(m, mode, paths.block.effective(source, g))
                    selected = distribution(paths, m, new)
                    agree_action = agree_id = True
                    for i, (a, b) in enumerate(zip(anchor, new, strict=True)):
                        row = tally[(k, name, g, label, i + 1)]
                        row["n"] += 1
                        row["same_action"] += int(a.action == b.action)
                        row["same_ranker"] += int(a.ranks[a.action] == b.ranks[b.action])
                        row["same_list"] += int(baseline[i] == selected[i])
                        if mode == "probe":
                            ai, bi = a.reviewers[a.transfer], b.reviewers[b.transfer]
                            row["same_transfer"] += int(a.transfer == b.transfer)
                            row["same_reviewer"] += int(ai == bi)
                            if i < 4:
                                agree_action &= a.transfer == b.transfer
                                agree_id &= ai == bi
                            if i == 3:
                                row["four_actions_equal"] += int(agree_action)
                                row["four_reviewers_equal"] += int(agree_id)


def hits(paths, menu, target):
    return tuple(None if v is None else (v & target).bit_count() for v in paths.options[menu])


def ranking(series, values):
    for r in series:
        yield r.turn, r.ranks, r.action, r.later, apply(values, r.ranks), None, r.observation.now


def reviewing(paths, menu, series, values):
    for r, nxt, votes in review_decisions(paths, menu, series):
        indices = r.reviewers, nxt.ranks
        yield (r.turn, indices, r.transfer, apply(nxt.later, votes), apply(apply(values, nxt.ranks), votes),
               votes, apply(nxt.observation.now, votes))


def evaluate(counters, key, records):
    result = {}
    for turn, indices, act, delayed, final, votes, immediate in records:
        for phase, counts in (("delayed", delayed), ("target", final)):
            row = counters[key + (turn, phase)]
            check = [n for n in immediate if n is not None]
            row["immediate_equal"] += int(len(check) > 1 and max(check) == min(check))
            label = common(row, act, counts, votes)
            result[turn, phase] = (indices, label)
    return result


def transitions(counters, key, before, after):
    need(before.keys() == after.keys())
    for slot, (old_menu, start) in before.items():
        new_menu, stop = after[slot]
        row = counters[key + slot + (start, stop)]
        row["n"] += 1
        row["identical_menu"] += int(old_menu == new_menu)


class Counts:
    def __init__(self):
        self.stability = defaultdict(Counter)
        self.decisions = defaultdict(Counter)
        self.transitions = defaultdict(Counter)
        self.phases = Counter()
        self.boundary = Counter()

    def before(self, paths):
        changes(paths, self.stability)
        for k, arm in enumerate(ARMS):
            final = paths.run(k, "native")[-1]
            self.boundary[arm, final.transfer] += 1

    def after(self, paths, target):
        for m, menu in enumerate(ARMS):
            target_hits = hits(paths, m, target)
            actual = paths.run(m, "native")
            for name, stream in (("rank", ranking(actual, target_hits)),
                                 ("review", reviewing(paths, m, actual, target_hits))):
                root = (name, "native", menu, -1, menu)
                values = evaluate(self.decisions, root, stream)
                for (turn, phase), (_, first) in values.items():
                    if phase == "delayed":
                        second = values[turn, "target"][1]
                        self.phases[name, menu, turn, first, second] += 1
            for j, mode in enumerate(RESTARTS):
                key = KEYS[j]
                level = "review" if key == "S" else "rank"
                for a, arm in enumerate(ARMS):
                    previous = []
                    for g in range(6):
                        rows = paths.run(m, mode, paths.block.effective(a, g))
                        stream = (reviewing(paths, m, rows, target_hits) if level == "review" else
                                  ranking(rows, target_hits))
                        root = (level, key, arm, g, menu)
                        current = evaluate(self.decisions, root, stream)
                        for start in ([g - 1] if g > 0 else []) + ([1] if g == 5 else []):
                            pair = level, key, arm, start, g, menu
                            transitions(self.transitions, pair, previous[start], current)
                        previous.append(current)

    def export(self, early):
        fields = {"stability": self.stability, "boundary": self.boundary} if early else {
            "decisions": self.decisions, "transitions": self.transitions, "phases": self.phases}
        return {label: [(*key, obj[key]) for key in sorted(obj)] for label, obj in fields.items()}
