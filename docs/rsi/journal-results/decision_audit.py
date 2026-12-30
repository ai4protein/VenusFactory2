"""Post hoc decisions at a fixed native prefix. See DECISIONS.md."""

from collections import Counter, defaultdict
from hashlib import sha256
import sys

import external_recount as r
from evidence_tables import export, value

CHECK = r.check
CATEGORIES = ("flat", "disjoint", "tied", "departure")
DIRECT = ("adapted", "cold", "rotated")
ACTIONS = r.ACTIONS
SAME = ("identical", "reordered", "equal_score")
FLOW = ("improved", "worsened", *SAME)
MEASURES = ("available", "gain", "shortfall", "audit_gain", "native_minus_audit", "ceiling_minus_draft",
            "active_minus_draft", "positive", "negative")


def nearest(n, d):
    q, s = divmod(n, d)
    return q + int(s * 2 > d or (s * 2 == d and q % 2 == 1))


def select(menus, codes):
    CHECK(len(codes) == len(menus) == 24)
    CHECK(all(len(row) in (2, 3) and len(row) == len(set(row)) and set(row) <= set("01234567")
              for row in menus))
    CHECK(all(c in "012" and int(c) < len(row) for c, row in zip(codes, menus, strict=True)))
    return tuple(int(row[int(c)]) for row, c in zip(menus, codes, strict=True))


def score(plan, weights):
    return sum(weights[k] for k in plan)


def transition(old, new, weights):
    """Exact method equality > equality up to permutation > equal terminal utility."""
    delta = score(new, weights) - score(old, weights)
    switches = sum(a != b for a, b in zip(old, new, strict=True))
    redistributed = sum((Counter(new) - Counter(old)).values())
    CHECK(redistributed <= switches)
    if delta:
        CHECK(redistributed)
        case = "improved" if delta > 0 else "worsened"
    elif redistributed:
        case = "equal_score"
    elif switches:
        case = "reordered"
    else:
        case = "identical"
    return Counter({case: 1}, cells=1, switches=switches, redistributed=redistributed,
                   positive=max(delta, 0), negative=min(delta, 0), gain=delta)


def audit_sheet(plan, observed):
    CHECK(len(observed) == 8 and len(plan) == 24)
    CHECK(all(len(row) == 4 and all(type(x) is int and 0 <= x <= 10**6 for x in row)
              for row in observed))
    return [tuple(nearest(sum(observed[m][i] for m in plan[h:h+6]), 6) for h in range(0, 24, 6))
            for i in range(4)]


def compare(sheets, step, entry, scores, reference=False):
    judge, back, action, target, ratings = entry
    CHECK(0 <= judge < step <= 4 and (back is None or 0 <= back < judge))
    indices = {"keep": judge}
    if ratings is not None:
        CHECK(action in ACTIONS and len(ratings) == 2 + (back is not None))
        if ratings[1] is not None:
            indices["install"] = step
        if back is not None:
            indices["restore"] = back
    else:
        CHECK(action in ("failed", "repeat"))
    selected = action if ratings is not None else "keep"
    CHECK(indices[selected] == target)
    totals = {k: sum(sheets[i][step-1]) for k, i in indices.items()}
    visible = {k: nearest(x - totals["keep"], 4) for k, x in totals.items()}
    terminal = {k: scores[i] for k, i in indices.items()}
    if reference and ratings is not None:
        CHECK(ratings == [visible.get(k) for k in ACTIONS[:len(ratings)]], "audit score")
        CHECK(selected == max(visible, key=visible.get), "audit tie order")
    return visible, terminal, selected


def top(items):
    best = max(items.values())
    return {k for k, v in items.items() if v == best}


def account(visible, terminal, selected, draft):
    CHECK(set(terminal) == set(visible) and selected in terminal and visible["keep"] == 0)
    CHECK(terminal.get("install", draft) == draft)
    winners = top(visible)
    optimum = top(terminal)
    audit = next(k for k in ACTIONS if k in winners)
    best = max(terminal.values())
    realized = terminal[selected]
    delta = realized - terminal["keep"]
    gap = best - realized
    versus = realized - terminal[audit]
    out = Counter(cells=1, alternatives=int(len(terminal) > 1), flat_audit=int(len(winners) == len(visible)),
                  with_opportunity=int(best > terminal["keep"]), available=best - terminal["keep"],
                  gain=delta, shortfall=gap, audit_gain=terminal[audit]-terminal["keep"],
                  native_minus_audit=versus, ceiling_minus_draft=best-draft, active_minus_draft=realized-draft,
                  positive=max(delta, 0), negative=min(delta, 0), changed=int(audit != selected),
                  beat_audit=int(versus > 0), lost_to_audit=int(versus < 0), errs=int(gap > 0))
    out[selected] = 1
    out[selected+"_gain"] = delta
    out[selected+"_shortfall"] = gap
    out[selected+"_errors"] = int(gap > 0)
    if gap:
        if len(visible) == len(winners):
            case = "flat"
        elif not winners & optimum:
            case = "disjoint"
        elif selected in winners:
            case = "tied"
        else:
            case = "departure"
        out["mistake_"+case] = 1
        out["gap_"+case] = gap
        out[selected+"_"+case] = 1
    return out


def consistency(c):
    CHECK(c["gain"] == c["available"] - c["shortfall"] == c["positive"] + c["negative"])
    CHECK(c["gain"] == c["audit_gain"] + c["native_minus_audit"])
    CHECK(c["active_minus_draft"] == c["ceiling_minus_draft"] - c["shortfall"])
    CHECK(c["changed"] >= c["beat_audit"] + c["lost_to_audit"])
    CHECK(c["errs"] == sum(c["mistake_"+k] for k in CATEGORIES))
    CHECK(c["shortfall"] == sum(c["gap_"+k] for k in CATEGORIES))
    CHECK(c["cells"] == sum(c[a] for a in ACTIONS))
    CHECK(c["gain"] == sum(c[a+"_gain"] for a in ACTIONS))
    CHECK(c["shortfall"] == sum(c[a+"_shortfall"] for a in ACTIONS))
    for a in ACTIONS:
        CHECK(c[a+"_errors"] == sum(c[a+"_"+k] for k in CATEGORIES))


def tabulate_counts(c):
    consistency(c)
    integers = ("cells", "alternatives", "forced", "flat_audit", "with_opportunity",
                "changed", "beat_audit", "lost_to_audit", "errs", *ACTIONS)
    row = {name: c[name] for name in integers}
    for k in CATEGORIES:
        row["mistake_"+k] = c["mistake_"+k]
    for k in MEASURES:
        row[k] = value(c[k])
    for k in CATEGORIES:
        row["gap_"+k] = value(c["gap_"+k])
    for a in ACTIONS:
        for k in ("errors", *CATEGORIES):
            row[a+"_"+k] = c[a+"_"+k]
        for k in ("gain", "shortfall"):
            row[a+"_"+k] = value(c[a+"_"+k])
    return row


def switching(rows, block_delta):
    for arm in r.ARMS:
        for cond in DIRECT:
            for g in range(1, 5):
                ident = arm, cond, g
                x = rows[ident]
                CHECK(x["cells"] == sum(x[m] for m in FLOW) == r.N)
                deltas = [block_delta[ident, b] for b in r.BLOCKS]
                CHECK(sum(deltas) == x["gain"] == x["positive"] + x["negative"])
                yield dict(arm=arm, condition=cond, generation=g,
                           **{k: x[k] for k in ("cells", "carried", *FLOW, "switches", "redistributed")},
                           blocks_positive=sum(d > 0 for d in deltas), blocks_negative=sum(d < 0 for d in deltas),
                           **{k: value(x[k]) for k in ("positive", "negative", "gain")})


def decisions(rows):
    for arm in r.ARMS:
        for g in range(1, 5):
            full = Counter()
            for judge in range(g):
                c = rows[arm, g, judge]
                full.update(c)
                yield dict(arm=arm, generation=g, judge=judge, **tabulate_counts(c))
            CHECK(full["cells"] == r.N)
            yield dict(arm=arm, generation=g, judge="all", **tabulate_counts(full))


def build(key):
    locks = r.lineage(key)
    files = locks["verified.lock"]["files"] | locks["results.lock"]["files"]

    def read(name):
        return r.read(name, files[name])

    visible = r.read("numeric.json", locks["support.lock"]["numeric"])
    CHECK(visible["last"] is None)
    audits = {j: first[2] for j, first, _ in visible["observations"] if j in r.JOURNALS and len(first) == 3}
    CHECK(list(audits) == list(r.JOURNALS))
    panels = read("menus.jsonl")
    ranks = read("ranks.json")["rows"]
    CHECK([j for j, _ in ranks] == list(r.JOURNALS))
    flow = defaultdict(Counter)
    blocks = Counter()
    gates = defaultdict(Counter)
    for b in r.BLOCKS:
        votes = read(f"choices_{b}.jsonl")
        values = read(f"utilities_{b}.jsonl")
        for (j, truth), panel, picks, priced in zip(ranks, panels, votes, values, strict=True):
            CHECK(picks["block"] == priced["block"] == b)
            CHECK(j == panel["unit"] == picks["unit"] == priced["unit"])
            prices = r.menu_cost(panel, truth["mrr"])
            weights = prices[0]
            for arm in r.ARMS:
                data, results = picks["arms"][arm], priced["arms"][arm]
                series, _, _ = r.profiles(panel, data, results, prices)
                CHECK(series["always"] == series["Y"])
                for condition in DIRECT:
                    plans = [select(panel["primary"], x) for x in data["choices"][condition]]
                    CHECK([score(plan, weights) for plan in plans] == results["scores"][condition])
                    for g in range(1, 5):
                        row = transition(plans[g-1], plans[g], weights)
                        if data["paths"]["active"][g-1][2] == "failed":
                            CHECK(row["identical"] == 1)
                            row["carried"] = 1
                        ident = arm, condition, g
                        flow[ident].update(row)
                        blocks[ident, b] += row["gain"]
                    if condition == "adapted":
                        sheets = [audit_sheet(plan, audits[j]) for plan in plans]
                y = series["Y"]
                for g in range(1, 5):
                    compare(sheets, g, data["paths"]["audit"][g-1], y, reference=True)
                    entry = data["paths"]["active"][g-1]
                    a = account(*compare(sheets, g, entry, y), y[g])
                    a["forced"] = int(entry[4] is None)
                    CHECK(a["gain"] == series["P"][g] - series["P"][g-1])
                    CHECK(a["active_minus_draft"] == series["P"][g] - y[g])
                    consistency(a)
                    gates[arm, g, entry[0]].update(a)
    return {"switches.csv": export(switching(flow, blocks)), "authority.csv": export(decisions(gates))}


def run(argv):
    CHECK(len(argv) == 2 and argv[0] in ("--verify", "--write"), "mode and SHA-256 of results.lock required")
    tables = build(argv[1])
    for name, data in tables.items():
        path = r.HERE / name
        if argv[0] == "--write":
            with path.open("xb") as f:
                f.write(data)
        CHECK(path.resolve() == path and not path.is_symlink() and data == path.read_bytes(), name)
        print(name, len(data.splitlines())-1, sha256(data).hexdigest())


if __name__ == "__main__":
    run(sys.argv[1:])
