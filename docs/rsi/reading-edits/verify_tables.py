"""Read-only audit from an anonymous panel, stored weights and reported tables.

This checks application of each saved ranking, not how its weights were fit.
No score, count or pass flag from the reported tables enters the calculation.
"""

from collections import Counter
from fractions import Fraction
from itertools import combinations
from random import Random


_FIXED = tuple(tuple(120 if i == j else 0 for j in range(6))
               for i in range(6)) + ((20,) * 6,)
_COPIES = dict(frozen=1, paired=1, peer=1, others=6, selector=1, supervised=1,
               permuted=32, simulated=32)
_COMPARISONS = tuple(k for k in _COPIES if k != "paired")
_SETS = tuple(combinations(range(8), 2))


def _require(valid, where):
    if not valid:
        raise ValueError("Reading audit mismatch at " + where)


def _equal(actual, expected, path):
    if isinstance(expected, Fraction):
        expected = round(float(expected), 9)
    _require(type(actual) is type(expected), path)
    if type(expected) is dict:
        _require(actual.keys() == expected.keys(), path + ".keys")
        for name, value in expected.items():
            _equal(actual[name], value, path + "." + name)
    elif type(expected) is list:
        _require(len(actual) == len(expected), path + ".length")
        for i, value in enumerate(expected):
            _equal(actual[i], value, f"{path}[{i}]")
    else:
        _require(actual == expected, path)


def _validate(panel):
    _require(type(panel) is list and len(panel) == 5, "windows")
    for wave in panel:
        _require(type(wave) is list and len(wave) == 8, "streams")
        for block in wave:
            _require(type(block) is list and block, "pools")
            for pool in block:
                _require(type(pool) is list and len(pool) == 8, "papers")
                for row in pool:
                    _require(type(row) is list and len(row) == 7
                             and all(type(x) is int for x in row) and row[6] in (0, 1),
                             "rank row")
                for j in range(6):
                    _require(sorted(row[j] for row in pool) == list(range(8)), "ranks")


def _pick(pool, weights):
    scores = [sum(row[j] * weights[j] for j in range(6)) for row in pool]
    first = scores.index(max(scores))
    scores[first] = -1
    return first, scores.index(max(scores))


def _histories(waves):
    """All prefixes have identical random draws through their common pools."""
    records = []
    equal_counts = [0] * 4
    for i in range(4):
        records.append(dict(earlier=0, eligible=0, shifted=[0] * 32 if i == 3 else [],
                            placebo_total=0, placebo_changes=0, selector=0))
    yields = [[0] * 7 for _ in range(4)]
    for parent, weights in enumerate(_FIXED):
        shuffle = [Random(510000 + k) for k in range(32)]
        placebo = [Random(620000 + k) for k in range(32)]
        for w, pools in enumerate(waves):
            for pool in pools:
                labels = [row[6] for row in pool]
                chosen = tuple(sorted(_pick(pool, weights)))
                other = tuple(i for i in range(8) if i not in chosen)
                hits = sum(labels[i] for i in chosen)
                can_fix = hits < 2 and hits < sum(labels)
                equal_counts[w] += int(parent == 6 and can_fix)
                matched = [pair for pair in _SETS if sum(labels[i] for i in pair) == hits]
                moved = sum(rng.choice(matched) != chosen for rng in placebo)
                for k, rng in enumerate(shuffle):
                    # Shuffle donor indices, including on constant-label pools.
                    donors = list(chosen)
                    rng.shuffle(donors)
                    rest = list(other)
                    rng.shuffle(rest)
                    if can_fix and any(labels[i] != labels[j] for i, j in
                                       zip(chosen + other, donors + rest, strict=True)):
                        records[-1]["shifted"][k] += 1
                for t in range(w, 4):
                    yields[t][parent] += hits
                    records[t]["eligible"] += int(can_fix)
                    records[t]["placebo_changes"] += moved
                    records[t]["placebo_total"] += 32
                    records[t]["earlier"] += int(parent == 6)
    for record, totals in zip(records, yields, strict=True):
        record["selector"] = totals.index(max(totals))
    return records, equal_counts


def _block(pools, trace, history, window, stream):
    scope = f"window {window} stream {stream}"
    _require(type(trace) is list and len(trace) == 7, scope + " parents")
    cache = {}

    def apply(weights):
        if weights not in cache:
            pairs = [_pick(pool, weights) for pool in pools]
            code = "".join(f"{i}{j}" for i, j in pairs)
            menu = [(frozenset((i, j)), pool[i][6] + pool[j][6])
                    for pool, (i, j) in zip(pools, pairs, strict=True)]
            cache[weights] = code, menu
        return cache[weights]

    fixed = [apply(w)[1] for w in _FIXED]
    diverse = ceiling = 0
    for menu in zip(*fixed, strict=True):
        diverse += int(len({pair for pair, _ in menu}) > 1)
        ceiling += max(hits for _, hits in menu)
    rows = []
    for p, plans in enumerate(trace):
        site = f"{scope} parent {p}"
        _require(type(plans) is dict and plans.keys() == _COPIES.keys(), site)
        choices = {}
        for method, copies in _COPIES.items():
            entries = plans[method]
            _require(type(entries) is list and len(entries) == copies, site + " " + method)
            choices[method] = []
            for i, entry in enumerate(entries):
                at = f"{site} {method}[{i}]"
                _require(type(entry) is dict and set(entry) == {"w", "choice"}, at)
                w = entry["w"]
                _require(type(w) is list and len(w) == 6
                         and all(type(x) is int and x >= 0 for x in w)
                         and sum(w) == 120, at + ".w")
                code, menu = apply(tuple(w))
                _equal(entry["choice"], code, at + ".choice")
                choices[method].append(menu)
        _equal(plans["frozen"][0]["w"], list(_FIXED[p]), site + " frozen")
        _equal(plans["selector"][0]["w"], list(_FIXED[history["selector"]]), site + " selector")
        _equal(plans["peer"][0], plans["others"][0], site + " cyclic")
        _equal(plans["supervised"], trace[0]["supervised"], site + " common fit")
        own = choices["paired"][0]
        hits = {"ceiling": ceiling}
        different = {}
        for method, runs in choices.items():
            hits[method] = sum(v for run in runs for _, v in run)
            different[method] = sum(pair != own[i][0] for run in runs
                                    for i, (pair, _) in enumerate(run))
        counts = dict(better=0, worse=0, gained=0, lost=0, replaced=0)
        for (before, a), (after, b) in zip(fixed[p], own, strict=True):
            counts["replaced"] += 2 - len(before & after)
            if a != b:
                counts["better" if b > a else "worse"] += 1
                counts["gained" if b > a else "lost"] += abs(b - a)
        rows.append(dict(hits=hits, different=different, counts=counts))
    return dict(window=window, stream=stream, history=history, n=len(pools),
                diverse=diverse, parents=rows)


def _means(cells):
    return {name: sum(cell[name] for cell in cells) / len(cells) for name in cells[0]}


def _advantages(means):
    return {k: means["paired"] - means[k] for k in _COMPARISONS}


def _results(blocks, sizes, correctable):
    cells, differences = {}, []
    totals = Counter()
    for b in blocks:
        for p, row in enumerate(b["parents"]):
            scale = {tag: b["n"] * n for tag, n in _COPIES.items()}
            scale["ceiling"] = b["n"]
            cells[b["window"], b["stream"], p] = {
                k: Fraction(row["hits"][k], scale[k]) for k in scale}
            differences.append({k: Fraction(row["different"][k], scale[k])
                                for k in _COMPARISONS})
            totals.update(row["counts"])
            totals["sets_changed"] += row["different"]["frozen"]
    by_window = [_means([v for (i, _, _), v in cells.items() if i == w]) for w in range(2, 6)]
    by_parent = [_means([v for (_, _, j), v in cells.items() if j == p]) for p in range(7)]
    average = _means(by_window)
    best = max(row["frozen"] for row in by_parent)
    delta = _advantages(average)
    drop = [_advantages(_means([v for (_, j, _), v in cells.items() if j != s]))
            for s in range(8)]
    different = _means(differences)
    pools = sum(b["n"] for b in blocks)
    diverse = sum(b["diverse"] for b in blocks)
    history = [b["history"] for b in blocks]
    final = [h for h in history if h["shifted"]]
    eligible = sum(h["eligible"] for h in final)
    shifted = [sum(z) for z in zip(*(h["shifted"] for h in final), strict=True)]
    gates = {
        "coverage": min(sizes) >= 3 and pools >= 160,
        "disagreement": (Fraction(diverse, pools) >= Fraction(3, 10)
                         and average["ceiling"] >= best + Fraction(1, 10)
                         and sorted(correctable)[1] >= 8),
        "assignment": (eligible > 0 and sorted(shifted)[8] >= Fraction(eligible, 5)
                       and different["permuted"] >= Fraction(1, 10)),
        "predictive": (min(d[k] for d in drop + [delta] for k in ("frozen", "permuted")) > 0
                       and delta["peer"] > 0
                       and sum(w["paired"] <= w["permuted"] for w in by_window) <= 1),
        "strength": (any(average[k] >= best + Fraction(1, 50)
                         for k in ("paired", "selector", "supervised"))
                     and by_parent[-1]["paired"] > by_parent[-1]["frozen"]),
    }
    return dict(checks=gates, passed=all(gates.values()), mean=average, windows=by_window,
                parents=by_parent, differences=delta, dropped_stream=drop, best_fixed=best,
                different=different, against_best=average["paired"] - best, switches=dict(totals),
                correctable=correctable, eligible=eligible, shifted=shifted, smallest=min(sizes),
                assessment=pools, diverse=diverse,
                simulated_moved=sum(h["placebo_changes"] for h in history),
                simulated_total=sum(h["placebo_total"] for h in history))


def verify(panel, decisions, summary) -> None:
    """Raise ValueError for malformed input or a mismatch in any published cell."""
    _validate(panel)
    _require(type(decisions) is list and len(decisions) == 32, "decision blocks")
    histories = [_histories([wave[s] for wave in panel[:4]]) for s in range(8)]
    correctable = [sum(v) for v in zip(*(counts for _, counts in histories), strict=True)]
    blocks = []
    for i, trace in enumerate(decisions):
        t, s = divmod(i, 8)
        blocks.append(_block(panel[t + 1][s], trace, histories[s][0][t], t + 2, s))
    sizes = [len(pools) for wave in panel for pools in wave]
    expected = dict(blocks=blocks, results=_results(blocks, sizes, correctable))
    _equal(summary, expected, "summary")
