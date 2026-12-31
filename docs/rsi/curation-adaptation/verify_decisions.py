"""Check public decision counts, paired error transitions and opportunity denominators."""
from collections import Counter, defaultdict
from itertools import product

from verify_usage import ARMS, check

ERRORS = ("optimal", "missed", "bad_install", "bad_return", "inferior_install", "inferior_return")
MODES = ("S", "F", "Z")
KINDS = ("rank", "review")
GRADES = ("delayed", "target")
ADJACENT = ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (1, 5))
ACTIONS = ("keep", "install", "return")
COMMON = ("n", *ACTIONS, "install_open", "return_open", "no_alternative", "immediate_equal")
VOTES = ("eligible", "vote_pairs", "agree_pairs", "agree_all", "changed_action")


def indexed(rows, width):
    result = {}
    for *key, value in rows:
        check(len(key) == width and tuple(key) not in result)
        result[tuple(key)] = value
    return result


def turns(kind):
    check(kind in KINDS)
    return range(1, 6 if kind == "rank" else 5)


def stability(data, n):
    """All rows precede target scoring. Comparisons use a common G1 on the same menu."""
    stable = indexed(data["stability"], 5)
    expected = set(product(MODES, ARMS, range(6), ARMS, range(1, 6)))
    check(stable.keys() == expected)
    for (mode, source, rev, menu, t), counts in stable.items():
        check(counts["n"] == n and all(type(v) is int and 0 <= v <= n for v in counts.values()))
        check(counts["same_ranker"] <= counts["same_list"])
        if rev == 1:
            check(all(v == n for v in counts.values()))
        if mode == "S":
            if t == 1:
                check(counts["same_action"] == n and counts["same_ranker"] == n)
            if t == 4:
                check(counts["four_actions_equal"] <= counts["same_transfer"])
                check(counts["four_reviewers_equal"] <= counts["same_reviewer"])
                check(counts["four_actions_equal"] == counts["four_reviewers_equal"])
    edges = indexed(data["boundary"], 2)
    check(set(edges) <= set(product(ARMS, range(3))) and all(v > 0 for v in edges.values()))
    for menu in ARMS:
        check(sum(v for (m, _), v in edges.items() if m == menu) == n)
    return stable, edges


def visits():
    for menu in ARMS:
        for role in KINDS:
            yield role, "native", menu, -1, menu
        for mode, source, g in product(MODES, ARMS, range(6)):
            yield "review" if mode == "S" else "rank", mode, source, g, menu


def checked_rows(rows, n):
    table = indexed(rows, 7)
    check(len(table) == 1566)
    for key in visits():
        kind, mode, arm, g, menu = key
        match = (*COMMON, *VOTES) if kind == "review" else COMMON
        for t in turns(kind):
            previous = None
            for phase, maximum in zip(GRADES, (2, 16), strict=True):
                item = Counter(table[(*key, t, phase)])
                check(all(type(v) is int and (v >= 0 or k == "hit_change") for k, v in item.items()))
                check(item["n"] == n and sum(item[k] for k in ACTIONS) == n)
                check(sum(item[k] for k in ERRORS) == n)
                check(item["positive"] + item["negative"] + item["zero"] == n)
                check(item["negative"] == item["bad_install"] + item["bad_return"])
                check(item["positive"] + item["negative"] <= n - item["keep"])
                check(item["missed"] <= item["keep"])
                check(item["equal"] + item["no_alternative"] <= item["optimal"])
                check(0 <= item["immediate_equal"] <= n - item["no_alternative"])
                check(n - item["optimal"] <= item["shortfall"] <= (n - item["optimal"]) * maximum)
                check(item["positive"] - maximum * item["negative"] <= item["hit_change"])
                check(item["hit_change"] <= maximum * item["positive"] - item["negative"])
                for move in ("install", "return"):
                    check(item["bad_" + move] + item["inferior_" + move] <= item[move])
                    check(item[move] <= item[move + "_open"] <= n)
                if t == 1:
                    check(item["return_open"] == 0)
                if kind == "review":
                    check(item["eligible"] == n + item["install_open"] + item["return_open"])
                    check(item["changed_hits"] == item["positive"] + item["negative"])
                    check(item["changed_hits"] <= item["changed_action"] <= n - item["keep"])
                    check(item["agree_pairs"] <= item["vote_pairs"] <= 3 * n)
                    check(item["agree_all"] + item["no_alternative"] + item["changed_action"] <= n)
                    check(item["different_vote_flat_hits"] <= item["equal"])
                if previous is not None:
                    check(all(previous[k] == item[k] for k in match))
                if mode != "native" and g in (0, 1):
                    check(item == table[kind, mode, "matched", g, menu, t, phase])
                previous = item
    return table


def bijection(counts, left, right):
    check(all(x in ERRORS and y in ERRORS and type(v) is int and v > 0
              for (x, y), v in counts.items()))
    check(all(sum(n for (x, _), n in counts.items() if x == k) == left.get(k, 0)
              and sum(n for (_, y), n in counts.items() if y == k) == right.get(k, 0) for k in ERRORS))


def confirm(data, n):
    """Compare both margins for every cross-tabulation, including all zero cells."""
    rows = checked_rows(data["decisions"], n)
    phases = defaultdict(dict)
    for (role, menu, t, x, y), count in indexed(data["phases"], 5).items():
        phases[role, menu, t][x, y] = count
    for role, menu in product(KINDS, ARMS):
        for t in turns(role):
            key = (role, "native", menu, -1, menu, t)
            bijection(phases.pop((role, menu, t)), *(rows[key + (p,)] for p in GRADES))
    check(not phases)
    groups = defaultdict(dict)
    for key, count in indexed(data["transitions"], 10).items():
        check(0 <= count["identical_menu"] <= count["n"])
        groups[key[:-2]][key[-2:]] = count["n"]
    for mode, source, menu, (early, late), phase in product(MODES, ARMS, ARMS, ADJACENT, GRADES):
        kind = "review" if mode == "S" else "rank"
        for t in turns(kind):
            tests = groups.pop((kind, mode, source, early, late, menu, t, phase))
            before, after = (rows[kind, mode, source, g, menu, t, phase] for g in (early, late))
            bijection(tests, before, after)
    check(not groups)
    return rows


def summary(rows):
    """Keep the native turns separate. Counts pool opportunities only for fixed restarts."""
    result = defaultdict(Counter)
    for (role, mode, arm, g, menu, t, stage), data in rows.items():
        k = role, mode, arm, t if mode == "native" else g, stage
        result[k].update(data)
    return dict(result)


def outcomes(counts):
    return [counts[k] for k in ("n", "keep", "missed", "install_open", "install", "bad_install",
                                "return_open", "return", "bad_return", "inferior_install",
                                "inferior_return", "optimal", "shortfall", "hit_change")]
