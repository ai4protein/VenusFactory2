"""Read five numerical archives beside this file. Emit Markdown on stdout only."""
from collections import Counter
import json
from math import hypot, isclose, sqrt
from pathlib import Path
from statistics import mean, median, stdev


PATHS = tuple(map(str, range(1, 13)))
G = range(6)
ACTIONS = ("reject", "accept", "rollback")
NAMES = {
    "aligned": "Aligned", "shuffled": "All shuffled",
    "reject": "Shuffle refusals", "accept": "Shuffle acceptances",
    "rollback": "Shuffle withdrawals", "empty": "Empty", "empirical": "Empirical sign",
    "prior4": "Fixed prior", "all": "Always use", "none": "Never use", "install": "Always install",
}
END = ("g1", "g3", "empty", "empirical", "prior4", "install", "shuffled")
COMPARISONS = (*END, *ACTIONS, "gain_g1", "gain_g3")
LABELS = dict(NAMES, g1="Aligned G1", g3="Aligned G3",
              gain_g1="Alignment advantage vs G1", gain_g3="Alignment advantage vs G3")
SCALE = 80 * 200
SLOT = 2 * 2304 * 200
CRITICAL = 3.6004467144133496  # t(11), upper tail 0.05 / (2 * 12)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def close(a, b):
    check(type(a) in (float, int) and isclose(a, b, abs_tol=1e-10, rel_tol=0),
          "Inconsistent statistical archive")


def fmt(x):
    return f"{x:.6f}" if isinstance(x, float) else str(x)


def table(title, columns, rows):
    def line(values):
        check(len(values) == len(columns), "Inconsistent table width")
        return "| " + " | ".join(map(fmt, values)) + " |"

    return "\n".join(["## " + title, "", line(columns), line(["---"] * len(columns)),
                      *(line(row) for row in rows)])


def units(v):
    check(type(v) in (float, int) and 0 <= v <= 100, "Invalid loss in percentage points")
    amount = round(v*SCALE)
    close(v, amount/SCALE)
    return amount


def trajectories(report, losses):
    n = report["support"]["groups"]
    check(n >= 200 and set(losses) == set(NAMES), "Incomplete assessment")
    raw = {}
    totals = {}
    for k in NAMES:
        data = losses[k]
        check(set(data) == set(PATHS) and all(
            len(path) == 6 and all(len(values) == n for values in path)
            for path in data.values()), "Invalid trajectory dimensions")
        raw[k] = {p: [list(map(units, row)) for row in data[p]] for p in PATHS}
        totals[k] = [sum(sum(rows[g]) for rows in raw[k].values()) for g in G]
        for g in G:
            close(report["means"][k][g], totals[k][g]/(SCALE*12*n))
    aligned = totals["aligned"]
    gap = [totals["shuffled"][g]-aligned[g] for g in G]
    for g in G:
        close(report["alignment"][g], gap[g]/(SCALE*12*n))
    labels = ["Method", *(f"G{g}" for g in G)]
    curves = [[name, *(v/(SCALE*12*n) for v in totals[k])] for k, name in NAMES.items()]
    gains = [[name, *((totals[k][g]-aligned[g])/(SCALE*12*n) for g in G)]
             for k, name in NAMES.items() if k != "aligned"]
    return raw, totals, [
        table("Mean loss in percentage points per period", labels, curves),
        table("Paired savings in percentage points, comparator minus aligned loss", labels, gains),
    ]


def contrast(cells, key):
    baseline = cells["aligned"][5]
    if key in ("g1", "g3"):
        return cells["aligned"][int(key[-1])] - baseline
    if key.startswith("gain"):
        g = int(key[-1])
        return cells["shuffled"][5] - baseline - cells["shuffled"][g] + cells["aligned"][g]
    return cells[key][5] - baseline


def contrasts(report, raw, totals):
    n = report["support"]["groups"]
    check(set(report["contrasts"]) == set(COMPARISONS), "Wrong comparison family")
    paths = {k: [0]*12 for k in COMPARISONS}
    groups = {k: [0]*n for k in COMPARISONS}
    for j, p in enumerate(PATHS):
        for i in range(n):
            cells = {k: [v[i] for v in d[p]] for k, d in raw.items()}
            for k in COMPARISONS:
                value = contrast(cells, k)
                paths[k][j] += value
                groups[k][i] += value
    estimates, deletions = [], []
    passed = {}
    for k in COMPARISONS:
        reference = report["contrasts"][k]
        deltas = {}
        for axis, margin, other in (("path", paths[k], n), ("group", groups[k], 12)):
            means = [v/(other*SCALE) for v in margin]
            dropped = [(sum(margin)-v)/((len(margin)-1)*other*SCALE) for v in margin]
            for field, data in (("by_"+axis, means), ("leave_"+axis, dropped)):
                for observed, computed in zip(reference[field], data, strict=True):
                    close(observed, computed)
            deltas[axis] = stdev(means)/sqrt(len(means))
            deltas[axis+"_range"] = min(dropped), max(dropped)
            close(reference[axis+"_se"], deltas[axis])
        point = sum(paths[k])/(12*n*SCALE)
        width = CRITICAL*hypot(deltas["path"], deltas["group"])
        low, high = point-width, point+width
        close(reference["pp"], point)
        close(reference["adjusted"][0], low)
        close(reference["adjusted"][1], high)
        threshold = 0.01 if k in END else 0
        passed[k] = low > threshold
        estimates.append([LABELS[k], point, deltas["path"], deltas["group"],
                          low, high, threshold, "Yes" if passed[k] else "No"])
        deletions.append([LABELS[k], *deltas["path_range"], *deltas["group_range"],
                          sum(v > 0 for v in paths[k]), sum(v < 0 for v in paths[k]), paths[k].count(0)])
    close(report["statistics"]["critical_t11"], CRITICAL)
    signs = report["support"]["sign_groups"]
    valid = n >= 200 and all(signs[a+"_"+s] >= 20 for a in ACTIONS for s in ("positive", "negative"))
    useful = valid and all(passed[k] for k in END)
    three = useful and all(passed[k] for k in ACTIONS)
    aligned = totals["aligned"]
    gap = [totals["shuffled"][g]-aligned[g] for g in G]
    steady = all(aligned[g] <= aligned[g-1] and gap[g] >= gap[g-1] for g in range(2, 6))
    sustained = (three and passed["gain_g1"] and passed["gain_g3"] and steady
                 and aligned[5] < aligned[3] and gap[5] > gap[3])
    criteria = dict(support=valid, useful=useful, all_actions=three, sustained=sustained)
    check(criteria == report["criteria"], "Joint criteria disagree")
    return [
        table("G5 comparisons in percentage points with simultaneous intervals",
              ["Comparator or change", "Saving", "Path SE", "Group SE", "Lower", "Upper",
               "Threshold", "Lower exceeds threshold"], estimates),
        table("Ranges after deleting one path or one group and signs of path means",
              ["Comparator or change", "Path min", "Path max", "Group min", "Group max",
               "Positive", "Negative", "Zero"], deletions),
        table("Joint criteria", ["Sign support", "Practical improvement", "All actions", "Sustained"],
              [["Met" if flag else "Unmet" for flag in criteria.values()]]),
    ]


def endpoints(events, raw):
    def changed(left, right):
        return ", ".join(k for k in ACTIONS if left[k] != right[k]) or "None"

    rows = []
    for path in PATHS:
        retained = [e["retained"] for e in events[path]]
        versions = raw["aligned"][path]
        means = [mean(v)/SCALE for v in versions]
        for g in (1, 3):
            if retained[g-1] == retained[4]:
                check(versions[g] == versions[5], "Identical program with inconsistent loss")
        rows.append([path, changed(retained[0], retained[4]), changed(retained[2], retained[4]),
                     means[1], means[3], means[5], means[1]-means[5], means[3]-means[5]])
    return table("Retained parameter changes by path and aligned mean loss in percentage points",
                 ["Path", "Changed since G1", "Changed since G3", "G1", "G3", "G5",
                  "G1 minus G5", "G3 minus G5"], rows)


def decisions(data, audit):
    histories = data["histories"]
    check(set(histories) == set(PATHS) and len(data["usage"]) == 60, "Incomplete schedule")
    errors = {(e["generation"], str(e["path"])): e for e in audit["process"]["events"]}
    check(len(errors) == len(audit["process"]["events"]), "Repeated terminal event")
    events, totals, flags, regret, budget = [], Counter(), [], [], []
    for g in range(1, 6):
        usage, counts = [], Counter()
        for path in PATHS:
            event = histories[path][g-1]
            slot = f"g{g}-p{path}"
            call = data["usage"][slot]
            usage.append(call)
            check(event["slot"] == slot and event["error"] == call["error"], "Delivery mismatch")
            a, b, c = event["savings"]
            check([a, b, c] == [x["loss"]-y["loss"] for x, y in
                                zip(event["old"], event["trial"], strict=True)], "Savings mismatch")
            status = ("failed" if event["error"] else "initialize" if g == 1 else
                      "reject" if a <= 0 else "rollback" if a+b <= 0 else "accept")
            check(event["action"] == status, "Gate mismatch")
            if g == 1:
                continue
            counts[status] += 1
            if status == "failed":
                check(a == b == c == 0, "Nonzero saving on failure")
                continue
            chosen = {"reject": 0, "rollback": b, "accept": b+c}[status]
            best = max(0, b, b+c)
            gap = best-chosen
            counts["gap"] += gap
            counts["costly"] += gap > 0
            flagged = (c < 0 if status == "accept" else c > 0)
            counts["unflagged_costly"] += not flagged and gap > 0
            if flagged:
                ref = errors.pop((g, path))
                check((ref["error"], ref["chosen"], ref["best"]) ==
                      ("false_"+status, chosen, best), "Terminal event disagreement")
                close(ref["regret_pp"], gap/SLOT)
                counts["false_"+status] += 1
                counts["free"] += gap == 0
                counts["flag_gap"] += gap
                events.append([g, path, status, b, c, chosen, best, gap/SLOT])
        delivery = audit["process"]["generations"][g-1]["delivery"]
        success = sum(not s["error"] for s in usage)
        check(success == delivery["success"], "Delivery count disagreement")
        tokens = []
        for name in ("input_tokens", "output_tokens", "total_tokens"):
            known = sum(s[name] for s in usage if s.get(name) is not None)
            missing = sum(s.get(name) is None for s in usage)
            check((known, missing) == (delivery["known"][name], delivery["missing"][name]),
                  "Usage mismatch")
            tokens.extend([known, missing])
        budget.append([g, len(usage), success, len(usage)-success, *tokens])
        if g == 1:
            continue
        totals.update(counts)
        for label, group in [(g, counts)] + ([("All", totals)] if g == 5 else []):
            delivered = sum(group[k] for k in ACTIONS)
            slots = delivered+group["failed"]
            flags.append([label, *[group[k] for k in ACTIONS], group["failed"],
                          *[group["false_"+k] for k in ACTIONS], group["free"]])
            regret.append([label, group["costly"], group["unflagged_costly"],
                           group["flag_gap"], group["gap"], group["gap"]/SLOT,
                           group["gap"]/(SLOT*slots), group["gap"]/(SLOT*delivered) if delivered else "NA"])
    check(not errors, "Unmatched terminal events")
    budget.append(["All", *(sum(col) for col in list(zip(*budget))[1:])])
    return [
        table("Proposal delivery and observed token counts",
              ["Round", "Slots", "Valid", "Failed", "Input", "Missing input", "Output",
               "Missing output", "Total", "Missing total"], budget),
        table("Development decisions and terminal sign discrepancies",
              ["Round", "Reject", "Accept", "Withdraw", "Failed", "Reject with C > 0",
               "Accept with C < 0", "Withdraw with C > 0", "Flagged with zero regret"], flags),
        table("Development regret across all post-initialization slots",
              ["Round", "Costly", "Unflagged costly", "Flagged regret (bp)", "Total regret (bp)",
               "Sum of slot means (pp)", "Mean per slot (pp)", "Mean per delivery (pp)"], regret),
        table("Terminal sign discrepancies and realized values",
              ["Round", "Path", "Decision", "B (bp)", "C (bp)", "Chosen (bp)",
               "Best feasible (bp)", "Regret (pp)"], events or [["None"]+["-"]*7]),
    ]


def branches(report, totals, components):
    info = report["support"]
    signs, capacities = info["sign_groups"], info["positive_capacity_pp"]
    opportunities = 80*info["groups"]
    check(info["opportunities"] == opportunities, "Wrong denominator")
    support = [[k, info["groups"], signs[k+"_positive"], signs[k+"_negative"], capacities[k]]
               for k in ACTIONS]
    rows = []
    for g, cell in enumerate(components["aligned"]):
        count = cell["offers"]
        check(count == opportunities*12 and totals["aligned"][g] == cell["cost"], "Wrong component totals")
        total = [0]*4
        for k in ACTIONS:
            changed, better, worse, net = [cell[k+"_"+field] for field in
                                            ("changed", "corrected", "introduced", "savings")]
            check(0 <= better+worse <= changed, "Inconsistent switch counts")
            rows.append([g, k, count, changed, better, worse, changed-better-worse, net/(200*count)])
            total = [x+y for x, y in zip(total, (changed, better, worse, net))]
        changed, better, worse, net = total
        check(changed <= count and net == totals["empty"][g]-totals["aligned"][g],
              "Branch gains do not recover the paired saving")
        rows.append([g, "All", count, changed, better, worse, changed-better-worse, net/(200*count)])
    return [
        table("Test groups with possible gains and harms from switching the original action",
              ["Action", "Groups", "Positive", "Negative", "Perfect switch gain (pp)"], support),
        table("Aligned decisions relative to the empty rule across repeated paths",
              ["Round", "Original action", "All path opportunities", "Changed", "Better",
               "Worse", "Unchanged loss after switch", "Net saving (pp)"], rows),
    ]


def sensitivity(report):
    data = report["reassignments"]
    draws = data["draws"]
    check([d["repeat"] for d in draws] == list(range(32)), "Incomplete sensitivity analysis")
    rows = []
    for k in ("shuffled", *ACTIONS):
        for metric, name, ref in (("curve_pp", "G5", None), ("g5_minus_g1_pp", "G5 minus G1", 1),
                                  ("g5_minus_g3_pp", "G5 minus G3", 3)):
            values = []
            for draw in draws:
                series = draw[k]["curve_pp"]
                value = series[5] if metric == "curve_pp" else draw[k][metric]
                if metric != "curve_pp":
                    close(value, series[5]-series[ref])
                values.append(value)
            aligned = report["means"]["aligned"]
            delta = [a-b for a, b in zip(report["means"][k], aligned, strict=True)]
            close(values[0], delta[5] if metric == "curve_pp" else delta[5]-delta[ref])
            row = [NAMES[k], name, values[0]]
            for label, subset in (("summary", values), ("additional", values[1:])):
                item = data[label][k][metric]
                if metric == "curve_pp":
                    item = item[5]
                for x, y in zip((item["median_pp"], *item["range_pp"]),
                                (median(subset), min(subset), max(subset)), strict=True):
                    close(x, y)
                signs = [sum(v > 0 for v in subset), sum(v < 0 for v in subset), subset.count(0)]
                check(signs == [item[field] for field in ("positive", "negative", "ties")],
                      "Permutation sign counts disagree")
                row.extend([median(subset), min(subset), max(subset), "/".join(map(str, signs))])
            rows.append(row)
    return table("Alignment advantage in percentage points under repeated reassignments",
                 ["Shuffled", "Measure", "Main", "All median", "All min", "All max", "All + / - / 0",
                  "Extra median", "Extra min", "Extra max", "Extra + / - / 0"], rows)


def render(ledger, development, summary, components, losses):
    raw, totals, curves = trajectories(summary, losses)
    notes = table("Reading the tables", ["Quantity", "Interpretation"], [
        ["Loss", "Lower is better. A positive paired saving favors the aligned learner. "
         "The alignment advantage equals shuffled loss minus aligned loss."],
        ["Uncertainty", "The 12 simultaneous two-sided intervals combine path and group standard "
         "errors in quadrature with a Bonferroni-adjusted t critical value of 3.600447 on 11 degrees "
         "of freedom. Paths share training and adaptation observations. Inference is conditional."],
        ["Delivery", "Missing counts refer to slots. Token sums include known values only. "
         "A failed slot carries forward the parent."],
        ["Terminal flag", "A flag depends on C alone. A rejected proposal with C above zero can "
         "still have no net benefit after the trial cost in B."],
        ["Regret", "For G2 through G5, subtract the chosen value from the maximum of 0, B and B+C. "
         "B and C are summed basis points. Divide each gap by 921,600 for percentage points per "
         "period across both blocks. Missing proposals contribute zero to the scheduled-slot mean."],
        ["Parameter changes", "Rows name tables with changed parameters. Different parameters can "
         "lead to the same decisions."],
        ["Support", "A group may contain both signs. Sign counts describe available opportunities. "
         "They do not measure coverage by fitted cells. Perfect switching uses future outcomes."],
        ["Decision counts", "Each path revisits the same test groups. Count changes on the common "
         "denominator of all path opportunities. Better, worse and neutral refer only to switches."],
        ["Reassignments", "All includes the main assignment and 31 extras. Extra excludes the main "
         "assignment. The draws reuse the same articles and delivered programs."],
    ])
    sections = [notes, *curves, *contrasts(summary, raw, totals),
                endpoints(ledger["histories"], raw), *decisions(ledger, development),
                *branches(summary, totals, components), sensitivity(summary)]
    return "\n\n".join(sections)


if __name__ == "__main__":
    base = Path(__file__).resolve().parent
    names = ("decisions", "development", "summary", "components", "losses")
    print(render(*(json.loads((base / (name+".json")).read_bytes()) for name in names)))
