"""Recover endpoints and ceilings from serialized selected sets and ranking indices alone."""
from fractions import Fraction

ARMS = ("matched", "displaced", "withheld")
FIXED = ("static", "latest", "greedy", "frozen", "coupled", "cumulative",
         "no_review_return", "no_rank_return", "linear", "quadratic")


def check(condition):
    if not condition:
        raise ValueError("selection or score mismatch")


def selections(record):
    """A second implementation of all restart, control and evolving summaries."""
    masks = record["masks"]
    check(len(masks) == 3 and all(len(menu) == 6 for menu in masks))
    lookup = {}
    for *path, series in record["choices"]:
        check(tuple(path) not in lookup and len(series) == 5)
        lookup[tuple(path)] = tuple(masks[path[-1]][r[2]] for r in series)
    check(len(lookup) == 189)
    series = {}
    cumul = []
    for a, menu in enumerate(masks):
        latest = menu[0]
        installed = (latest,) + lookup["native", a]
        for t, draft in enumerate(menu):
            if draft is not None:
                latest = draft
            series["N", a, t] = (installed[t],)
            series["D", a, t] = (latest,)
            for mode in ("F", "Z", "S"):
                all_menus, selected, last = [], [], []
                for k, name in enumerate(ARMS):
                    turns = lookup[mode, a, t, k][1:]
                    series[mode + "." + name, a, t] = turns
                    all_menus.extend(turns)
                    last.append(turns[-1])
                    if a != k:
                        selected.extend(turns)
                    else:
                        series[mode + "+", a, t] = turns
                series[mode, a, t] = tuple(all_menus)
                series[mode + "*", a, t] = tuple(selected)
                series[mode + ".end", a, t] = tuple(last)
        for mode in FIXED[:8]:
            series[mode, a, 5] = (lookup[mode, a][-1],)
        cumul.extend(lookup["cumulative", a][1:])
    for name, mask in zip(FIXED[8:], record["fixed"], strict=True):
        series[name, 0, 5] = (mask,)
    series["C", 0, 5] = tuple(cumul)
    check(len(series) == 441)
    for row in series.values():
        check(len(row) in (1, 3, 4, 8, 12))
        check(all(type(x) is int and 0 <= x < 2 ** 80 and x.bit_count() == 16 for x in row))
    return series


def comparison(picks, labels=None):
    """With no labels return the absolute upper limits, otherwise actual signed differences."""
    def pair(a, b):
        left, right = picks[a], picks[b]
        check(len(left) == len(right))
        if labels is None:
            count = sum((x ^ y).bit_count() // 2 for x, y in zip(left, right, strict=True))
        else:
            check(type(labels) is int and 0 <= labels < 2 ** 80)
            count = sum((x & labels).bit_count() for x in left) - sum((y & labels).bit_count() for y in right)
        return count * 24 // len(left)

    def step(code, before=1, now=5):
        return pair((code, 0, now), (code, 0, before))

    def ref(code, arm, reverse=False):
        lhs, rhs = (arm, 0) if reverse else (0, arm)
        return pair((code, lhs, 5), (code, rhs, 5)) + pair((code, rhs, 1), (code, lhs, 1))

    def delayed(before=1, now=5, tag=""):
        return step("F" + tag, before, now) + step("Z" + tag, now, before)

    values = dict(S_change=step("S"), S_foreign=step("S*"))
    for k in (1, 2):
        values["S_vs_" + ARMS[k]] = ref("S", k)
    values.update(S_vs_base=step("S", 0), S_vs_cumulative=pair(("S", 0, 5), ("C", 0, 5)),
                  F_change=step("F"), L_change=delayed(), L_foreign=delayed(tag="*"),
                  L_final=pair(("F", 0, 5), ("Z", 0, 5)))
    for k in (1, 2):
        values["L_vs_" + ARMS[k]] = ref("F", k) + ref("Z", k, True)
    for g in (2, 3, 4, 5):
        values[f"S_to_{g}"] = step("S", g - 1, g)
        values[f"L_to_{g}"] = delayed(g - 1, g)
    for control in FIXED:
        values["N_vs_" + control] = pair(("N", 0, 5), (control, 0, 5))
    for k in (1, 2):
        values["N_vs_" + ARMS[k]] = pair(("N", 0, 5), ("N", k, 5))
    check(len(values) == 32)
    return values


def precision(picks, labels):
    scores = {key: Fraction(sum((x & labels).bit_count() for x in group), len(group) * 16)
              for key, group in picks.items()}
    for name, arm, g in list(scores):
        if name.startswith("F"):
            scores["L" + name[1:], arm, g] = scores[name, arm, g] - scores["Z" + name[1:], arm, g]
    return scores


def countercheck(cases, truths, applicable, frame, recorded, curves, intervals):
    """Read each anonymous cell again independently, including author exclusion."""
    totals = {}
    check(len(applicable) == len(frame.venues))
    names = recorded["columns"]
    tables = []
    for flag, label in enumerate(("primary", "sensitivity")):
        groups = {}
        for pos, journal in enumerate(frame.venues):
            if not (flag and frame.overlaps[pos]):
                groups.setdefault(journal, []).append(pos)
        order = [groups[k] for k in sorted(groups)]
        weight = 12 * len(groups)
        totals[label] = {}
        cells = recorded[label]
        denom = recorded[label + "_unit"]
        check(len(cells) == 12 and all(len(row) == len(order) for row in cells))
        tables.append((flag, label, order, weight, cells, denom))
    count = 0
    for b, block in enumerate(cases):
        by_pair = []
        for key in applicable:
            picks = selections(block[key])
            effects = comparison(picks, truths[key])
            check(list(effects) == names)
            metrics = precision(picks, truths[key])
            by_pair.append((tuple(effects.values()), metrics))
        count += 1
        for flag, label, order, weight, cells, denom in tables:
            for j, group in enumerate(order):
                summed = [sum(by_pair[i][0][k] for i in group) for k in range(32)]
                check(len(cells[b][j]) == 32)
                check(all(x * denom == y * 384 * len(group) for x, y in zip(summed, cells[b][j], strict=True)))
                for i in group:
                    for key, value in by_pair[i][1].items():
                        totals[label][key] = totals[label].get(key, 0) + value / (weight * len(group))
    check(count == 12)
    for flag, label, order, weight, cells, denom in tables:
        for test, column in enumerate(intervals["rows"]):
            estimate = sum(v[test] for w in cells for v in w) / (weight * denom)
            check(column["test"] == names[test] and column["sensitivity" if flag else "estimate"] == estimate)
    seen = set()
    for name, arm, g, value, sensitivity in curves:
        key = name, ARMS.index(arm), g
        check(key not in seen)
        seen.add(key)
        check(float(totals["primary"][key]) == value)
        check(float(totals["sensitivity"][key]) == sensitivity)
    check(set(totals["primary"]) == set(totals["sensitivity"]) == seen)
    return len(seen)
