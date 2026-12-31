"""Account for all adjacent changes on the already fixed article pairs and menus."""
from collections import Counter, defaultdict
import sys

from analysis_tables import agree, csv_bytes, deliver
import article_bounds as bounds
from list_changes import AFTER, BEFORE, add, labels
from verify_usage import ARMS, ROOT, check, valid

STATES = ("together", "rejoined", "separate")
ACTIONS = ("keep", "install", "return")


def stacks(path, menu):
    """Reconstruct the whole ranking stack. Reviewer indices are not ranking indices."""
    check(len(path) == 5 and len(menu) == 6 and menu[0] is not None)
    ranks = [0]
    for g, row in enumerate(path, 1):
        action, _, selected, _ = row
        check(action in range(3) and type(selected) is int)
        start = tuple(ranks)
        if action == 1:
            check(menu[g] is not None)
            ranks.append(g)
        if action == 2:
            check(len(ranks) > 1)
            ranks.pop()
        check(selected == ranks[-1] and menu[selected] is not None)
        yield start, selected


def classify(before, after):
    check(len(before) == len(after) == 5)
    seen = False
    for t, ((x, old), (y, new)) in enumerate(zip(before, after, strict=True)):
        if x == y:
            state = "rejoined" if seen else "together"
        else:
            check(t > 0 and seen)
            state = "separate"
        yield t, state, new, old
        seen |= old != new


def emit(record):
    """Compare indices before accessing labels. First-turn contrasts have their own rows."""
    paths = {tuple(row[:-1]): row[-1] for row in record["choices"]}
    check(len(paths) == len(record["choices"]) == 189)
    check(len(record["masks"]) == 3)
    for idx, arm in enumerate(ARMS):
        menu = record["masks"][idx]
        latest = 0
        for g, (stack, now) in enumerate(stacks(paths["native", idx], menu), 1):
            action = paths["native", idx][g - 1][0]
            offer = g if menu[g] is not None else stack[-1]
            draft = g if menu[g] is not None else latest
            items = (("N", ACTIONS[action], now, stack[-1]), ("offer", "current", offer, stack[-1]),
                     ("D", "latest", draft, latest), ("gap", "installed_vs_draft", now, draft))
            for key, part, left, right in items:
                yield (arm, g, key, part), left, right, menu[left], menu[right]
            latest = draft
        for m, ranks in enumerate(record["masks"]):
            for method in ("S", "F", "Z"):
                previous = list(stacks(paths[method, idx, 0, m], ranks))
                for g in range(1, 6):
                    current = list(stacks(paths[method, idx, g, m], ranks))
                    for turn, section, left, right in classify(previous, current):
                        if turn == 0:
                            check(method != "S" or left == right)
                            section = "first_turn"
                        yield (arm, g, method, section), left, right, ranks[left], ranks[right]
                    previous = current


def report(panel, arm, g, counts, size, scale, scores):
    early, late = [], []
    gain, divisor = {}, {}
    for metric, parts in (("N", ACTIONS), ("D", ("latest",)), ("gap", ("installed_vs_draft",)),
                          ("offer", ("current",)), *((k, ("first_turn", *STATES)) for k in ("S", "F", "Z"))):
        scored = 0
        number = weight = 0
        for part in parts:
            data = counts[panel, arm, g, metric, part]
            n, changed, overlap = (data[k] for k in BEFORE[:3])
            check(0 <= overlap <= changed <= n and overlap <= data["replaced_positions"] <= 16 * overlap)
            first = part == "first_turn"
            factor = 3 if first else 12 if metric in ("S", "F", "Z") else 1
            if first:
                check(n == 3 * size and data["weight"] == 3 * scale)
            else:
                number += n
                weight += data["weight"]
            denominator = 16 * factor * scale
            heading = [panel, arm, g, metric, part]
            if part == "keep":
                check(overlap == changed == 0)
            early.append([*heading, size * factor, *(data[k] for k in BEFORE),
                          data["bound"] / denominator])
            if scores is None:
                continue
            check(sum(data[k] for k in AFTER[:3]) == overlap)
            positive, negative = data["positive_contribution"], data["negative_contribution"]
            check(0 <= positive + negative <= data["bound"])
            delta = positive - negative
            if not first:
                scored += delta
            late.append([*heading, n, *(data[k] for k in AFTER), positive, negative, denominator, delta / denominator])
        times = 12 if metric in ("S", "F", "Z") else 1
        check(number == times * size and weight == scale * times)
        gain[metric] = scored
        divisor[metric] = 16 * weight
        if scores is not None and metric != "offer":
            if metric == "gap":
                expected = scores["N", arm, g] - scores["D", arm, g]
            else:
                expected = scores[metric, arm, g] - scores[metric, arm, g - 1]
            agree(scored / divisor[metric], expected)
    if scores is not None:
        check(divisor["F"] == divisor["Z"])
        agree((gain["F"] - gain["Z"]) / divisor["F"], scores["L", arm, g] - scores["L", arm, g - 1])
    return early, late, gain


def compute(groups, ids, source, weights, final=None):
    bins = defaultdict(Counter)
    instances = Counter()
    if final:
        check(set(final[0]) == set(ids) and set(final[1]) == set(weights))
    for k, record in source:
        panel = groups[k][0]
        instances[k] += 1
        for key, *views in emit(record):
            add(bins[(panel, *key)], *views, None, weights[panel][k], None if final is None else final[0][k])
    check(instances == dict.fromkeys(ids, 12))
    early, late = [], []
    for panel, unit in weights.items():
        check(set(unit) == {k for k in ids if groups[k][0] == panel})
        size, scale = 12 * len(unit), 12 * sum(unit.values())
        scores = final[1][panel] if final else None
        for arm in ARMS:
            last = 0
            for g in range(1, 6):
                a, b, values = report(panel, arm, g, bins, size, scale, scores)
                check(values["N"] == values["D"] + values["gap"] - last)
                last = values["gap"]
                early.extend(a)
                late.extend(b)
    check(len(early) == len(weights) * 270 == len(bins))
    check(len(late) == (len(early) if final else 0))
    return early, late


def run(args):
    check(len(args) == 2 and args[0] in ("--record-scope", "--check-scope", "--record", "--check"))
    check(valid(args[1]))
    pre, write = args[0].endswith("-scope"), args[0].startswith("--record")
    if pre and write:
        check(all(not (ROOT / k).exists() for k in ("target.lock", "results.lock", "outcomes.json")))
    review, final = (args[1], None) if pre else labels(args[1])
    groups, ids, keys, _ = bounds.materials(review)
    weights = {k: bounds.layout(groups, k, False)[0] for k in bounds.PANELS}
    early, late = compute(groups, ids, bounds.records(ids, keys), weights, final)
    fields = "panel arm revision metric component "
    deliver({"revision_scope.csv": csv_bytes(
        fields + "instances " + " ".join(BEFORE) + " contribution_limit", early)}, pre and write)
    if not pre:
        deliver({"revision_effects.csv": csv_bytes(fields + "n " + " ".join(AFTER) +
                 " positive_numerator negative_numerator denominator net", late)}, write)


if __name__ == "__main__":
    run(sys.argv[1:])
