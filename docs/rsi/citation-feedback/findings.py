"""Paired test scores and prespecified diagnostics. No generation or journal selection."""

from collections import Counter, defaultdict
from fractions import Fraction as Q

from contrasts import DEN, panel
from decisions import SCENARIOS
from experience import ARMS
from pricing import Prices, ledger, log_methods, log_path
from trial import ACTION
from transport import need, pack


def sequence(b, prices, base, main, history, book):
    raw = [base, *main["checkpoints"]]
    levels = [prices.checkpoint(v) for v in raw]
    for g, entry in enumerate(raw):
        log_methods(book["methods"][g], b, prices.order, entry["adapted"], prices.main)
        log_methods(book["approvals"][g], b, prices.order, entry["approval"], prices.approve)
    log_path(book["native"], b, prices.order, main["paths"]["active"], levels)
    paths = prices.paths(main["paths"], levels)
    mixes = [prices.single(v) for v in main["swap"]]
    omissions = {}
    training = []
    for k, exp in main["omissions"].items():
        omission = exp["error"]
        neutral = exp["matched_count"]
        omitted = [len(row["omit"]) for row in omission["practice"]]
        need(omitted == [len(row["omit"]) for row in neutral["practice"]])
        training.append(dict(role=k, counts=omitted))
        omissions[k] = [prices.single(case["actions"]) for case in (omission, neutral)]
    need(set(omissions) == set(ACTION))
    resets = [None if row is None else prices.checkpoint(row, False) for row in main["reset"]]
    need(len(history) == len(resets) == 4 and len(mixes) == 2)
    subjects = []
    for j in prices.order:
        trajectory = {k: [v[j][k] for v in levels] for k in levels[0][j]}
        need(set(trajectory).isdisjoint(paths))
        trajectory.update({k: v[j] for k, v in paths.items()})
        trajectory["selectors"] = prices.selectors[j]
        need(all(len(trajectory[k]) == 5 for k in SCENARIOS))
        tests = []
        for g, offer in enumerate(history, 1):
            alt = resets[g - 1]
            if offer is None:
                need(alt is None)
                tests.append(None)
            else:
                key = offer["aim"]
                final = levels[g][j][key]
                tests.append([final - levels[g - 1][j][key], final - alt[j][key]])
        A, B = trajectory["adapted"][2:4]
        m, n = (v[j] for v in mixes)
        # Twice the symmetric contribution of each component.
        update = n - A + B - m
        choose = m - A + B - n
        need(update + choose == 2 * (B - A))
        profile = {k: [trajectory["adapted"][4] - v[j] for v in vals] for k, vals in omissions.items()}
        subjects.append(
            dict(
                j=j,
                series=trajectory,
                hypotheses=tests,
                update_twice=update,
                choice_twice=choose,
                omissions=profile,
            )
        )
    return dict(omitted=training, results=subjects)


def materials(data, groups, base, histories, read):
    prices = Prices(data, groups)
    need(pack(base) == pack(prices.world.base()))
    books = {a: ledger() for a in ARMS}
    scores = {}
    for b in range(8):
        for a in ARMS:
            scores[b, a] = sequence(b, prices, base["root"], read(b, a), histories[b, a], books[a])
    accounts = {
        a: {k: [v.export() for v in group] for k, group in reg.items()} for a, reg in books.items()
    }
    references = dict(
        order=list(prices.order),
        methods=[prices.methods[j] for j in prices.order],
        selectors=[prices.selectors[j] for j in prices.order],
    )
    return scores, accounts, references


def arrange(scores, order):
    paired = []
    for b in range(8):
        subset = {arm: scores[b, arm]["results"] for arm in ARMS}
        need(all([r["j"] for r in rows] == list(order) for rows in subset.values()))
        paired.append([{a: subset[a][i]["series"] for a in ARMS} for i in range(len(order))])
    return paired


def summarize(rows):
    """Keep values as exact sums. Denominator is public and common across series."""
    return {
        k: list(map(sum, zip(*(r["series"][k] for r in rows), strict=True)))
        for k in rows[0]["series"]
        if k != "selectors"
    }


def proposals(submissions, rows, n):
    checks = []
    need(len(rows) == n)
    for g, log in enumerate(submissions, 1):
        need(log["generation"] == g)
        offer = log["proposal"]
        effect = [r["hypotheses"][g - 1] for r in rows]
        report = dict(case=log["case"], status=log["status"], changed=log["changed"], generation=g)
        if offer is not None:
            a, b = map(sum, zip(*effect, strict=True))
            revised = offer["lever"] in log["changed"]
            need(revised or b == 0)
            report.update(
                aim=offer["aim"],
                lever=offer["lever"],
                revised=revised,
                observed=a,
                reset=b,
                concordant=a > 0 and b > 0,
            )
        else:
            need(all(v is None for v in effect))
        checks.append(report)
    return checks


def diagnostics(scores, logs, order):
    n = len(order)
    out = {}
    for a in ARMS:
        all_rows = []
        detail = []
        rationale = []
        trace = Counter()
        for b in range(8):
            entry = scores[b, a]
            for d in entry["omitted"]:
                trace[d["role"]] += sum(d["counts"])
            rows = entry["results"]
            all_rows.extend(rows)
            detail.append(summarize(rows))
            versions = [v for v in logs if v["block"] == b and v["arm"] == a]
            need(len(versions) == 4)
            rationale.extend(proposals(versions, rows, n))
        total = summarize(all_rows)
        omit = {
            k: list(map(sum, zip(*(r["omissions"][k] for r in all_rows), strict=True))) for k in ACTION
        }
        components = [sum(v[k] for v in all_rows) for k in ("update_twice", "choice_twice")]
        need(sum(components) == 2 * (total["adapted"][3] - total["adapted"][2]))
        out[a] = dict(
            all=total,
            blocks=detail,
            hypotheses=rationale,
            g3_twice=components,
            omitted_counts=dict(trace),
            omission_effects=omit,
        )
    return dict(overall_denominator=DEN * n * 8, block_denominator=DEN * n, arms=out)


def publication_sensitivity(paired, order, members):
    """Drop each known publisher and all associated journals, allowing overlaps."""
    clusters = defaultdict(set)
    missing = []
    for i, j in enumerate(order):
        publishers = members[j]["publishers"]
        if None in publishers:
            missing.append(j)
        for pub in publishers:
            if pub is not None:
                clusters[pub].add(i)
    effects = [[panel(x) for x in block] for block in paired]
    out = {}
    n = len(order)
    for metric in effects[0][0]:
        tasks = [sum(v[metric] for v in seq) for seq in zip(*effects, strict=True)]
        total = sum(tasks)
        vals = []
        for code, ids in clusters.items():
            if len(ids) == n:
                continue
            remaining = total - sum(tasks[i] for i in ids)
            size = DEN * 8 * (n - len(ids))
            vals.append((Q(remaining, size), code, len(ids), remaining, size))

        def item(row):
            return list(row[1:])

        out[metric] = dict(smallest=item(min(vals)), largest=item(max(vals))) if vals else None
    return dict(unknown=missing, counts={str(k): len(v) for k, v in clusters.items()}, effects=out)
