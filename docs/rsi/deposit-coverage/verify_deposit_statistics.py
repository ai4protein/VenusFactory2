"""Check the transfer analysis independently, optionally redrawing both sets of intervals."""
from collections import Counter, defaultdict
from fractions import Fraction
import re

from deposit_service import need, sha
from verify_access_statistics import bootstrap, extract, rounded, rows

SCALE = 160_000_000
SEEDS = {"journal": 300041, "member": 300042}
REQUIRED = {"learning": 19, "decisions": 9, "procedure": 9}


def redraw(matrices, assignments, repetitions, seed):
    # Explicitly sum all journal observations at each block and member.
    # Put the number of journal occurrences through the same random draws.
    columns = defaultdict(list)
    for j, key in enumerate(assignments):
        columns[key].append(j)
    grouped = {key: [[sum(row[j] for j in members) for members in columns.values()] for row in grid]
               for key, grid in matrices.items()}
    grouped["occurrences"] = [[len(m) for m in columns.values()] for _ in range(12)]
    data = bootstrap(grouped, len(columns), seed, repetitions)
    return data.pop("occurrences"), data


def order_statistics(entry, count, *, samples=None, denominators=None):
    """Verify ranks by counting strict and weak inequalities, without re-sorting."""
    need(len(entry["ranks"]) == 4 and re.fullmatch("[a-f0-9]{64}", entry["draws"]))
    if samples is not None:
        import numpy as np
        need(entry["draws"] == sha(samples.astype("<i8").tobytes()))
        need(len(samples) == count == len(denominators) and int(denominators.min()) > 0)
    elements = [Fraction(*v) for v in entry["ranks"]]
    need(elements == sorted(elements))
    bounds = []
    for offset, q in ((0, 1), (2, 39)):
        pos = Fraction(q*(count-1), 40)
        where = int(pos)
        pair = elements[offset:offset+2]
        if samples is not None:
            for index, ratio in enumerate(pair):
                rank = min(where+index, count-1)
                need(int(np.abs(samples).max())*ratio.denominator < 2**63)
                need(int(denominators.max())*abs(ratio.numerator) < 2**63)
                left, right = samples*ratio.denominator, denominators*ratio.numerator
                need(int((left < right).sum()) <= rank < int((left <= right).sum()), "draw rank")
        bounds.append((pair[0]+(pos-where)*(pair[1]-pair[0]))/SCALE)
    return bounds


def check_means(summary, entry, matrix, index, status, members, contact):
    n = len(members)
    name = index[1]+"_"+index[2]
    aggregate = summary["contrasts"][name]
    blocks = list(map(sum, matrix))
    totals = [sum(col) for col in zip(*matrix, strict=True)]
    point = Fraction(sum(totals), 12*n*SCALE)
    rounded(entry["estimate"], point)
    need(aggregate["by_block"] == blocks and int(entry["positive_blocks"]) == sum(b > 0 for b in blocks))
    independent = [Fraction(sum(blocks)-v, 11*n*SCALE) for v in blocks]
    rounded(entry["block_min"], min(independent))
    rounded(entry["block_max"], max(independent))
    kept = []
    for k, group in enumerate(dict.fromkeys(members)):
        others = [v for v, m in zip(totals, members, strict=True) if m != group]
        need(aggregate["by_member"][k] == sum(totals)-sum(others))
        if others:
            kept.append(Fraction(sum(others), 12*len(others)*SCALE))
    need(len(aggregate["by_member"]) == len(set(members)))
    if kept:
        rounded(entry["member_min"], min(kept))
        rounded(entry["member_max"], max(kept))
    else:
        need(entry["member_min"] == entry["member_max"] == "")
    subsets = []
    for label in ("fit_free", "neither"):
        allowed = [v for i, v in enumerate(totals) if status[i][1] == "0" and (label == "fit_free" or not contact[i])]
        need(int(entry[label+"_n"]) == len(allowed))
        if allowed:
            rounded(entry[label], Fraction(sum(allowed), 12*len(allowed)*SCALE))
        else:
            need(entry[label] == "")
        subsets.append([len(allowed), sum(allowed)])
    need(subsets == aggregate["without_matches"])
    return point


def confirm(raw, members, contact, means, table, report, *, repeat=False, count=50_000):
    n = len(members)
    need(n == len(contact) == report["journals"] and n > 0)
    need(all(type(v) is int for v in members) and all(type(f) is bool for f in contact))
    need(list(dict.fromkeys(members)) == list(range(len(set(members)))))
    need(report["scale"] == SCALE and report["blocks"] == 12 and report["sizes"] == list(Counter(members).values()))
    averages = list(rows(means))
    need(len(averages) == 15 and all(row["task"] == "link" for row in averages))
    data, status = extract(raw, n, averages)
    need(all(x == "0" for x, _ in status.values()))
    results, points = {}, {}
    for entry in rows(table):
        key = tuple(entry[k] for k in ("family", "metric", "reference", "criterion"))
        need(key in data and key not in results)
        results[key] = entry
        points[key] = check_means(report, entry, data[key], key, status, members, contact)
    titles = {key[1]+"_"+key[2] for key in results}
    need(len(titles) == 37 and results.keys() == data.keys() and titles == set(report["contrasts"]))
    need(set(report["analysis"]) == set(SEEDS))
    passed = {}
    for mode, seed in SEEDS.items():
        detail = report["analysis"][mode]
        need(detail["seed"] == seed and detail["repetitions"] == count and set(detail["contrasts"]) == titles)
        need(re.fullmatch("[a-f0-9]{64}", detail["sizes"]))
        totals, draws = None, {}
        if repeat:
            ids = members if mode == "member" else list(range(n))
            totals, draws = redraw(data, ids, count, seed)
            need(sha(totals.astype("<i8").tobytes()) == detail["sizes"])
        ok = defaultdict(list)
        for key, entry in results.items():
            family, score, reference, criterion = key
            item = detail["contrasts"][score+"_"+reference]
            lo, hi = order_statistics(item, count, samples=draws.get(key), denominators=totals)
            rounded(entry[mode+"_lo"], lo)
            rounded(entry[mode+"_hi"], hi)
            condition = {"gain": points[key]*500 >= 1 and lo > 0, "noninferior": lo*500 > -1,
                         "positive": lo > 0}[criterion]
            need(entry[mode+"_pass"] == str(int(condition)))
            ok[family].append(condition)
        need({f: len(v) for f, v in ok.items()} == REQUIRED)
        groups = {f: dict(required=len(v), met=sum(v), passed=all(v)) for f, v in ok.items()}
        need(detail["families"] == groups)
        passed[mode] = groups
    return {k: len(set(members)) >= 20 and all(passed[s][k]["passed"] for s in SEEDS) for k in REQUIRED}
