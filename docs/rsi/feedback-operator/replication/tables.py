"""Reconstruct pooled and source-specific evidence-code tables from local summaries.

Run from any directory. The only output is English Markdown on stdout.
"""
from collections import Counter
from hashlib import sha256
import json
from math import cos, isfinite, pi, sin, sqrt, tan
from pathlib import Path
from statistics import median


BASE = Path(__file__).resolve().parent
SOURCES = ("MOUSE", "HUMAN", "YEAST", "ARATH", "DROME", "CAEEL")
UNIT = 80*200
PATHS = tuple(map(str, range(1, 13)))
PACKETS = tuple(map(str, range(1, 61)))
BRANCHES = ("reject", "accept", "rollback")
FIXED = ("empty", "empirical", "prior4", "all", "none")
METHODS = ("aligned", "shuffled", *BRANCHES, "install", *FIXED)
PRACTICAL = ("g1", "g3", "empty", "empirical", "prior4", "install", "shuffled")
TESTS = (*PRACTICAL, *BRANCHES, "gain_g1", "gain_g3")
CONTROLS = ("mixed", "pooled", "parent", "empirical")
ARMS = ("paired", "mixed", "pooled")
NAMES = dict(aligned="Aligned", shuffled="All actions shuffled", reject="Refusals shuffled",
             accept="Continuations shuffled", rollback="Withdrawals shuffled",
             install="Always install", empty="Empty rule", empirical="Empirical rule",
             prior4="Fixed prior", all="Always use", none="Never use",
             g1="Aligned G1", g3="Aligned G3", gain_g1="Alignment gain since G1",
             gain_g3="Alignment gain since G3", mixed="Mixed", pooled="Pooled",
             paired="Paired", parent="Parent")


def check(ok, label):
    if not ok:
        raise ValueError(label)


def close(x, y, label):
    check(type(x) in (int, float) and isfinite(x) and abs(x-y) < 1e-10, label)


def vector(values, expected, label):
    check(len(values) == len(expected), label)
    for v, e in zip(values, expected):
        close(v, e, label)


def critical(alpha):
    """Student t with 11 df via integration after t = sqrt(11) tan(theta)."""
    def mass(theta):
        v = theta
        for k in range(2, 11, 2):
            v = (sin(theta)*cos(theta)**(k-1)+(k-1)*v)/k
        return v

    low, high = 0., pi/2
    goal = (1-alpha)*mass(high)
    for _ in range(60):
        x = (high+low)/2
        if mass(x) < goal:
            low = x
        else:
            high = x
    return sqrt(11)*tan((high+low)/2)


def sources(inventory, summary):
    names = inventory["group_sources"]
    split = summary["plan"]["splits"]
    check(set(names) == set(SOURCES), "Unexpected source names")
    ids = split["prior"]+split["adaptation"]+split["test"]
    check(len(split["prior"]) == len(split["adaptation"]) == 50 and len(split["test"]) >= 200
          and all(type(i) is int for i in ids) and sorted(ids) == list(range(1, len(names)+1)),
          "Invalid topic permutation or partition")
    # The columns follow the hashed test order. Topic identifiers are one-based.
    return [names[i-1] for i in split["test"]]


def units(value):
    check(type(value) in (float, int) and isfinite(value) and 0 <= value <= 100, "Invalid primary loss")
    raw = round(value*UNIT)
    close(value, raw/UNIT, "Inexact group-loss unit")
    return raw


def marginal(totals, scale):
    count = len(totals)
    total = sum(totals)
    sq = count*sum(v*v for v in totals)-total**2
    se = sqrt(sq/(count-1))/(count*scale)
    return se, [v/scale for v in totals], [(total-v)/((count-1)*scale) for v in totals]


def paired(matrix, record, fork=False):
    """Compute the two marginal errors from integer totals before scaling."""
    n = len(matrix[0])
    rows = list(map(sum, matrix))
    columns = list(map(sum, zip(*matrix, strict=True)))
    ratio = 5 if fork else 1
    check(len(rows) == 12*ratio and sum(rows) == sum(columns), "Inconsistent paired data")
    if fork:
        vector(record["by_packet"], [v/(n*UNIT) for v in rows], "Packet differences")
    parents = [sum(rows[i::12]) for i in range(12)]
    p, by_path, leave = marginal(parents, n*ratio*UNIT)
    q, by_group, leave_group = marginal(columns, 12*ratio*UNIT)
    center = sum(columns)/(n*12*ratio*UNIT)
    width = critical(.01 if fork else .05/12)*sqrt(p*p+q*q)
    bounds = [center-width, center+width]
    kind = "parent" if fork else "path"
    close(record["pp"], center, "Contrast direction or pooled estimate")
    close(record[kind+"_se"], p, "Path or parent uncertainty")
    close(record["group_se"], q, "Document uncertainty")
    vector(record["by_"+kind], by_path, "Path or parent contrasts")
    vector(record["leave_"+kind], leave, "Deletion contrasts")
    vector(record["by_group"], by_group, "Group contrasts")
    vector(record["adjusted"], bounds, "Multiplicity-adjusted interval")
    if not fork:
        vector(record["leave_group"], leave_group, "Group deletion contrasts")
    return dict(pp=center, adjusted=bounds, columns=columns, denom=12*ratio*UNIT,
                leave_range=[min(leave), max(leave)])


def trajectory(losses, summary, n):
    check(set(losses) == set(METHODS) and set(summary["contrasts"]) == set(TESTS),
          "Incomplete adaptation methods")
    raw = {}
    for k, series in losses.items():
        check(set(series) == set(PATHS) and all(len(c) == 6 and all(len(v) == n for v in c)
                                               for c in series.values()), "Incomplete paths")
        raw[k] = {p: [[units(x) for x in col] for col in series[p]] for p in PATHS}
    means = {}
    for k, series in raw.items():
        for path in PATHS:
            if k in FIXED:
                check(all(row == series["1"][0] for row in series[path]), "Variable fixed baseline")
            else:
                check(series[path][0] == raw["empty"][path][0], "Initial rules differ")
        means[k] = [sum(sum(v[g]) for v in series.values())/(12*n*UNIT) for g in range(6)]
        vector(summary["means"][k], means[k], "Adaptation mean "+k)
    totals = {k: [list(map(sum, zip(*(v[g] for v in raw[k].values()), strict=True))) for g in range(6)]
              for k in ("aligned", "shuffled")}
    advantage = [[b-a for a, b in zip(x, y)] for x, y in zip(totals["aligned"], totals["shuffled"])]
    vector(summary["alignment"], [sum(v)/(12*n*UNIT) for v in advantage], "Alignment")
    matrices = {k: [] for k in TESTS}
    for p in PATHS:
        aligned = raw["aligned"][p]
        shuffled = raw["shuffled"][p]
        for g in range(6):
            for i, a in enumerate(aligned[g]):
                check(sum(raw[k][p][g][i]-a for k in BRANCHES) == shuffled[g][i]-a,
                      "Action-level effects do not sum")
        for k in TESTS:
            if k.startswith("gain_"):
                g = int(k[-1])
                row = [shuffled[5][i]-aligned[5][i]-shuffled[g][i]+aligned[g][i] for i in range(n)]
            else:
                ref = aligned[int(k[-1])] if k in ("g1", "g3") else raw[k][p][5]
                row = [x-y for x, y in zip(ref, aligned[5])]
            matrices[k].append(row)
    tests = {k: paired(v, summary["contrasts"][k]) for k, v in matrices.items()}
    support = summary["support"]
    signs = support["sign_groups"]
    check(support["groups"] == n and support["opportunities"] == 80*n and
          set(signs) == {k+"_"+s for k in BRANCHES for s in ("positive", "negative")} and
          all(type(v) is int and 0 <= v <= n for v in signs.values()), "Invalid sign counts")
    if "checks" in summary and "support" in summary["checks"]:
        for k in BRANCHES:
            for s in ("positive", "negative"):
                check(signs[k+"_"+s] == summary["checks"]["support"][k][s], "Sign-support mismatch")
    valid = min(signs.values()) >= 20
    useful = valid and all(tests[k]["adjusted"][0] > .01 for k in PRACTICAL)
    all_actions = useful and all(tests[k]["adjusted"][0] > 0 for k in BRANCHES)
    sustained = (all_actions and all(tests[k]["adjusted"][0] > 0 for k in ("gain_g1", "gain_g3"))
                 and all(sum(advantage[g]) >= sum(advantage[g-1])
                         and means["aligned"][g] <= means["aligned"][g-1] for g in range(2, 6)))
    criteria = dict(support=valid, useful=useful, all_actions=all_actions, sustained=sustained)
    check(criteria == summary["criteria"], "Incorrect adaptation decision")
    return means, totals["aligned"], advantage, tests, criteria


def swap_test(packet_sums):
    observed = sum(packet_sums)
    exceed = 0
    for draw in range(1, 65536):
        bits = int(sha256(f"vf-fork-test-v1|{draw}".encode("ascii")).hexdigest(), 16)
        signed = sum(-x if bits & (1 << i) else x for i, x in enumerate(packet_sums))
        exceed += abs(signed) >= abs(observed)
    return dict(draws=65535, count=exceed, p=(1+exceed)/65536)


def proposals(losses, report, n, support):
    check(set(losses) == {"paired", *CONTROLS} and report["groups"] == n
          and set(report["contrasts"]) == set(CONTROLS), "Incomplete proposal methods")
    means = {}
    for k, series in losses.items():
        check(set(series) == set(PACKETS) and all(len(v) == n and
              all(type(x) is int and 0 <= x <= UNIT*100 for x in v) for v in series.values()),
              "Invalid integer proposal losses")
        means[k] = sum(map(sum, series.values()))/(60*n*UNIT)
        close(report["means"][k], means[k], "Proposal mean "+k)
        close(sum(report["action_pp"][k].values()), means[k], "Proposal components "+k)
    for packet in PACKETS:
        check(report["origin"][packet] == str(1+(int(packet)-1) % 12), "Wrong parent cluster")
    complete = report["complete"]
    check(len(set(complete)) == len(complete) and all(type(i) is int and 1 <= i <= 60 for i in complete),
          "Invalid complete packet list")
    tests, swaps = {}, {}
    for k in CONTROLS:
        matrix = [[x-y for x, y in zip(losses[k][p], losses["paired"][p])] for p in PACKETS]
        record = report["contrasts"][k]
        tests[k] = paired(matrix, record, True)
        close(sum(record["action_pp"].values()), tests[k]["pp"], "Proposal action accounting")
        for branch in BRANCHES:
            close(record["action_pp"][branch], report["action_pp"][k][branch]-
                  report["action_pp"]["paired"][branch], "Action contribution sign")
        if complete:
            close(record["complete_pp"], sum(sum(matrix[i-1]) for i in complete)/(len(complete)*n*UNIT),
                  "Complete-packet sensitivity")
        else:
            check(record["complete_pp"] is None, "No complete packets")
        if k in ARMS:
            swaps[k] = swap_test(list(map(sum, matrix)))
            check(swaps[k] == report["randomization"][k], "Within-packet swap test mismatch")
    delivered = [report["delivery"][k]["success"] for k in ARMS]
    check(all(type(v) is int and len(complete) <= v <= 60 for v in delivered), "Invalid delivery counts")
    criteria = dict(support=support, delivery=min(delivered) >= 48,
                    useful=all(tests[k]["adjusted"][0] > .01 for k in CONTROLS),
                    randomized=all(v["p"] < .025 for v in swaps.values()))
    criteria["generation_benefit"] = all(criteria.values())
    check(criteria == report["criteria"], "Incorrect proposal decision")
    return means, tests, swaps, criteria


def number(value):
    if value is None:
        return "NA"
    if 0 < abs(value) < .0000005:
        return f"{value:.4g}"
    return f"{value:.6f}"


def table(head, body):
    def row(cells):
        check(len(cells) == len(head), "Unequal table widths")
        return "| "+" | ".join(map(str, cells))+" |"
    return "\n".join([row(head), row(["---"]+["---:"]*(len(head)-1)), *map(row, body)])


def verdict(ok):
    return "Met" if ok else "Not met"


def format_interval(result):
    return "["+", ".join(map(number, result["adjusted"]))+"]"


def repeated(draws, tests):
    check(len(draws) == 32 and [d["repeat"] for d in draws] == list(range(32)), "Missing repeat")
    body = []
    for k in ("shuffled", *BRANCHES):
        close(draws[0][k]["curve_pp"][5], tests[k]["pp"], "Primary permutation")
        for period in (1, 3):
            if k == "shuffled":
                close(draws[0][k][f"g5_minus_g{period}_pp"], tests[f"gain_g{period}"]["pp"],
                      "Primary alignment contrast")
        values = [row[k]["curve_pp"][5] for row in draws[1:]]
        body.append([NAMES[k], number(median(values)), number(min(values)), number(max(values)),
                     sum(v > 0 for v in values), sum(v < 0 for v in values), values.count(0)])
    return table(["Reassignment", "Median", "Min", "Max", "Positive", "Negative", "Ties"], body)


def source_tables(names, aligned, advantage, tests, forks):
    indices = {s: [i for i, v in enumerate(names) if v == s] for s in SOURCES}
    counts = Counter(names)

    def mean(column, s, scale=12*UNIT):
        return sum(column[i] for i in indices[s])/(counts[s]*scale) if counts[s] else None

    def value(record, s):
        return number(mean(record["columns"], s, record["denom"]))

    first = [[s, counts[s], 150*counts[s],
              *(number(mean(aligned[g], s)) for g in (1, 3, 5)),
              *(number(mean(advantage[g], s)) for g in (1, 3, 5))] for s in SOURCES]
    second = [[s, value(tests["prior4"], s), value(tests["empirical"], s),
               value(forks["mixed"], s), value(forks["pooled"], s)] for s in SOURCES]
    omitted = []
    for label, contrasts in (("Adaptation", tests), ("Generation", forks)):
        for k, record in contrasts.items():
            col, scale = record["columns"], record["denom"]
            pieces = {s: sum(col[i] for i in indices[s]) for s in SOURCES}
            close(record["pp"], sum(pieces.values())/(len(names)*scale), "Source pooling mismatch")
            row = [label+" / "+NAMES[k], number(record["pp"])]
            for s in SOURCES:
                remain = len(names)-counts[s]
                raw = sum(pieces.values())-pieces[s]
                check(raw == sum(v for v, name in zip(col, names) if name != s), "Deletion sign mismatch")
                row.append(number(raw/(remain*scale) if remain else None))
            omitted.append(row)
    return [
        table(["Source", "Groups", "Papers", "Loss G1", "Loss G3", "Loss G5",
               "Advantage G1", "Advantage G3", "Advantage G5"], first),
        table(["Source", "G5 vs fixed prior", "G5 vs empirical", "Paired vs mixed", "Paired vs pooled"], second),
        "### Pooled contrasts after omitting each source",
        "Each source heading identifies the omitted test groups. The remaining groups receive equal "
        "weight. Training, prior estimation, adaptation, proposals and selection remain fixed.",
        table(["Contrast", "Full", *SOURCES], omitted)]


def render(inventory, summary, losses, fork_summary, fork_losses):
    names = sources(inventory, summary)
    n = len(names)
    means, aligned, advantage, tests, criteria = trajectory(losses, summary, n)
    fmeans, forks, swaps, fcriteria = proposals(fork_losses, fork_summary, n, criteria["support"])
    signs = summary["support"]["sign_groups"]
    sections = [
        "# Recovery of publication evidence codes",
        f"The test set contains {n:,} disjoint groups of 150 papers ({150*n:,} papers). Each group "
        f"contributes 80 paired decisions, giving {80*n:,} decisions per policy. Methods and paths "
        "share these documents. A match means that a publication was cited with the code.",
        "Losses and contrasts are in percentage points. Lower loss is better. Positive savings favor "
        "the aligned or paired condition. Intervals use the two marginal standard errors across "
        "document groups and paths or parents. The 12 adaptation intervals use a 5% Bonferroni family "
        "level. Each of the four generation intervals uses 99% coverage. Both use 11 degrees of freedom.",
        "## Adaptation over five generations",
        table(["Criterion", "Outcome"], [[label, verdict(criteria[k])] for k, label in (
            ("support", "At least 20 groups per sign in every action"),
            ("useful", "Support and all seven practical comparisons"),
            ("all_actions", "Practical improvement and all three action comparisons"),
            ("sustained", "All conditions for sustained improvement"))]),
        table(["Initial decision", "Groups with positive benefit", "Groups with negative benefit"],
              [[k.capitalize(), signs[k+"_positive"], signs[k+"_negative"]] for k in BRANCHES]),
        "One group can contain both signs. The alignment advantage equals loss after reassigning all "
        "three actions minus aligned loss. A positive gain since G1 or G3 means that this advantage grew.",
        table(["Loss or advantage", *[f"G{i}" for i in range(6)]],
              [[NAMES[k], *map(number, means[k])] for k in METHODS]+[
                  ["Alignment advantage", *(number(sum(v)/(12*n*UNIT)) for v in advantage)]]),
        "The first ten rows compare aligned G5 with each reference. The final two compare alignment "
        "advantages. The first seven lower bounds must exceed 0.01 and the other five must exceed zero. "
        "Sustained improvement also requires monotone loss and advantage from G1 onward.",
        table(["Reference or change", "Savings", "Adjusted interval", "Lower bound criterion"],
              [[NAMES[k], number(v["pp"]), format_interval(v),
                verdict(v["adjusted"][0] > (.01 if k in PRACTICAL else 0))] for k, v in tests.items()])]
    if "reassignments" in summary:
        sections += ["### Additional reassignments",
                     "G5 advantages across the 31 additional assignments use the same learners and documents.",
                     repeated(summary["reassignments"]["draws"], tests)]
    sections += [
        "## Proposal generation before selection",
        "Each of the 60 matched packages supplies one request per condition. Five packages share "
        "each parent. Failures retain the parent. The primary comparisons include all packages.",
        table(["Criterion", "Outcome"], [[label, verdict(fcriteria[k])] for k, label in (
            ("support", "Sign support"), ("delivery", "At least 48 deliveries per condition"),
            ("useful", "Four lower bounds above 0.01"), ("randomized", "Both swap tests below 0.025"),
            ("generation_benefit", "All conditions for a one-step generation benefit"))]),
        table(["Condition", "Loss", "Delivered", "Failed"],
              [[NAMES[k], number(fmeans[k]), fork_summary["delivery"][k]["success"] if k in ARMS else "NA",
                60-fork_summary["delivery"][k]["success"] if k in ARMS else "NA"] for k in (*ARMS, "parent", "empirical")]),
        f"The complete-package sensitivity includes {len(fork_summary['complete'])} packages. "
        "The two randomized comparisons use 65,535 within-package swaps with a plus-one correction.",
        table(["Paired vs", "Savings", "Adjusted interval", "Swap p", "Complete packages only"],
              [[NAMES[k], number(v["pp"]), format_interval(v), number(swaps[k]["p"]) if k in swaps else "NA",
                number(fork_summary["contrasts"][k]["complete_pp"])] for k, v in forks.items()]),
        "Signed contributions partition the savings by the original decision. The final columns "
        "show the range of point estimates after excluding each of the twelve parents in turn.",
        table(["Paired vs", "Refusal", "Continuation", "Withdrawal", "Min", "Max"],
              [[NAMES[k], *(number(fork_summary["contrasts"][k]["action_pp"][b]) for b in BRANCHES),
                *map(number, v["leave_range"])] for k, v in forks.items()]),
        "## Source-specific descriptions",
        "The source tables describe the same fitted models. Small sources may contribute few groups. "
        "The source comparisons carry no separate inferential decision. NA indicates no applicable estimate.",
        *source_tables(names, aligned, advantage, tests, forks),
        "Both experiments reuse the proposal streams from the topic study. Cross-task claims require "
        "the corresponding criteria in each corpus. These tables concern the evidence-code corpus alone."]
    return "\n\n".join(sections)


if __name__ == "__main__":
    inputs = ("inventory", "summary", "losses", "fork_summary", "fork_losses")
    print(render(*(json.loads((BASE/(k+".json")).read_bytes()) for k in inputs)))
