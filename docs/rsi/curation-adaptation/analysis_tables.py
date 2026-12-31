"""Prepare descriptive tables from public grouped records. No private data access."""
from collections import Counter
import csv
import io
import math
import sys

import verify_decisions as audit
from verify_usage import ARMS, ROOT, artifact, check, digest, valid

PANELS = ("same", "other")
COHORTS = ("blocks_00_05", "blocks_06_11")
MODES = ("S", "F", "Z", "L")
METHODS = ("static", "latest", "greedy", "frozen", "coupled", "cumulative", "no_review_return",
           "no_rank_return", "linear", "quadratic")
GROUPS = ("succession", "history", "persistence", "evolving")
LIMITS = ("S_change", "F_change", "L_change", "N_vs_static")


def agree(actual, expected):
    check(abs(actual - expected) < 5e-15, "inconsistent means")


def scores(rows, view=0):
    book = {(name, arm, g): values[view] for name, arm, g, *values in rows}
    check(len(book) == len(rows) == 567)
    for (key, arm, g), v in book.items():
        check(arm in ARMS and 0 <= g <= 5 and (-1 if key[0] == "L" else 0) <= v <= 1)
        if key[0] == "L":
            agree(v, book["F" + key[1:], arm, g] - book["Z" + key[1:], arm, g])
        if key in MODES:
            parts = [book[key + "." + a, arm, g] for a in ARMS]
            agree(v, sum(parts) / 3)
            agree(book[key + "+", arm, g], parts[ARMS.index(arm)])
            agree(book[key + "*", arm, g], (sum(parts) - parts[ARMS.index(arm)]) / 2)
        if g in (0, 1) and key in (*MODES, "N", "D"):
            agree(v, book[key, "matched", g])
    for arm in ARMS:
        agree(book["D", arm, 5], book["latest", arm, 5])
        agree(book["D", arm, 0], book["static", arm, 5])
        agree(book["N", arm, 0], book["static", arm, 5])
    return book


def paired(v):
    def difference(name, g=5, h=1, arm="matched"):
        return v[name, arm, g] - v[name, arm, h]

    result = {}
    for key in ("S", "L"):
        result[key + "_change"] = difference(key)
        result[key + "_foreign"] = difference(key + "*")
        for arm in ARMS[1:]:
            result[key + "_vs_" + arm] = difference(key) - difference(key, arm=arm)
        for t in range(2, 6):
            result[f"{key}_to_{t}"] = difference(key, t, t - 1)
    result["S_vs_base"] = difference("S", h=0)
    result["S_vs_cumulative"] = v["S", "matched", 5] - v["C", "matched", 5]
    result["F_change"] = difference("F")
    result["L_final"] = v["L", "matched", 5]
    for fixed in METHODS:
        result["N_vs_" + fixed] = v["N", "matched", 5] - v[fixed, "matched", 5]
    for other in ARMS[1:]:
        result["N_vs_" + other] = v["N", "matched", 5] - v["N", other, 5]
    check(len(result) == 32)
    return result


def subsets(cells, k):
    """The two diagnostic subsets keep the journal groups and never select by validity."""
    group = cells["primary"]
    check(len(group) == 12 and all(len(row) == len(group[0]) for row in group))
    denom = 6 * len(group[0]) * cells["primary_unit"]
    return [sum(items[k] for writer in group[j:j + 6] for items in writer) / denom for j in (0, 6)]


def contrasts(panel, agg, curves, cells, limits):
    full, alt = [paired(scores(curves, j)) for j in (0, 1)]
    check(set(cells["columns"]) == set(full) and len(agg["rows"]) == 32)
    check(agg["venues"] == limits["venues"] and agg["pairs"] == limits["pairs"])
    check(agg["retained_pairs"] == {"same": 93, "other": 113}[panel])
    results = []
    for k, (row, cap) in enumerate(zip(agg["rows"], limits["comparisons"], strict=True)):
        label = row["test"]
        check(cells["columns"][k] == label == cap["test"])
        check(row["group"] in GROUPS)
        check(abs(row["point_numerator"]) * cap["denominator"] <= cap["numerator"] * row["point_denominator"])
        check(not (row["qualifies"] and cap["insufficient"]))
        agree(full[label], row["estimate"])
        agree(alt[label], row["sensitivity"])
        parts = subsets(cells, k)
        agree(sum(parts) / 2, row["estimate"])
        flags = [row[key]["positive_bound"] for key in ("both", "writers", "journals")]
        sign = (200 * row["point_numerator"] >= row["point_denominator"] if label in LIMITS
                else row["point_numerator"] > 0)
        check(sign == row["sufficient_magnitude"])
        check(bool(sign and all(flags) and row["sensitivity"] > 0 and row["drop_writer"]["low"] > 0 and
                   row["drop_journal"]["low"] > 0) == row["qualifies"])
        bounds = [row[key]["familywise_lower"] for key in ("both", "writers", "journals")]
        direction = [row["directions"][group][field] for group in ("pairs", "writers", "journals")
                     for field in ("positive", "zero", "negative")]
        results.append([panel, row["group"], label, row["estimate"], row["both"]["lower95"], row["both"]["upper95"],
                        *bounds, row["drop_writer"]["low"], row["drop_writer"]["high"],
                        row["drop_journal"]["low"], row["drop_journal"]["high"], row["sensitivity"],
                        *parts, cap["absolute_limit"], cap["insufficient"], row["qualifies"], *direction])
    return results


def history(panel, curves):
    table = scores(curves)
    for arm in ARMS:
        for metric in ("S", "F", "L", "N", "D", "Z"):
            values = [table[metric, arm, g] for g in range(6)]
            yield [panel, arm, metric, *values, values[5] - values[1], values[5] - values[2]]


def decisions(panel, data, sample):
    streams = audit.confirm(data, sample)
    for (level, condition, origin, turn, grading), counts in sorted(audit.summary(streams).items()):
        yield [panel, level, condition, origin, turn, grading, *audit.outcomes(counts),
               *(counts[k] for k in ("positive", "negative", "zero", "no_alternative", "immediate_equal", "equal")),
               *(counts[k] if level == "review" else None for k in
                 (*audit.VOTES, "changed_hits", "different_vote_flat_hits"))]


def flow(panel, data):
    """Transitions can correct, introduce or exchange error types. Report both denominators."""
    out = {}
    for role, mode, arm, g, h, menu, t, measure, start, stop, counts in data["transitions"]:
        label = ("unchanged" if start == stop else "corrected" if stop == "optimal" else
                 "introduced" if start == "optimal" else "new_error_type")
        for subset, number in (("all", counts["n"]), ("same_menu", counts["identical_menu"])):
            rec = out.setdefault((role, mode, arm, g, h, measure, subset), Counter())
            rec["n"] += number
            rec[label] += number
            rec["start"] += int(start != "optimal") * number
            rec["stop"] += int(stop != "optimal") * number
    for key, record in sorted(out.items()):
        check(record["stop"] - record["start"] == record["introduced"] - record["corrected"])
        yield [panel, *key, *(record[k] for k in
               ("n", "start", "stop", "unchanged", "corrected", "introduced", "new_error_type"))]


def observed_agreement(panel, pre, sample):
    stable, boundary = audit.stability(pre, sample)
    for condition in audit.MODES:
        for arm in ARMS:
            for g in range(6):
                for menu in ARMS:
                    rows = [stable[condition, arm, g, menu, t] for t in (2, 3, 4, 5)]
                    transfers = [stable[condition, arm, g, menu, t] for t in (1, 2, 3, 4)]
                    compare = condition == "S"
                    yield [panel, condition, arm, g, menu, sample * 4,
                           *(sum(row[k] for row in rows) for k in ("same_action", "same_ranker", "same_list")),
                           *(sum(row[k] for row in transfers) if compare else None for k in
                             ("same_transfer", "same_reviewer")), sample if compare else None,
                           rows[2].get("four_actions_equal"), rows[2].get("four_reviewers_equal")]


def csv_bytes(header, rows):
    sink = io.StringIO(newline="")
    out = csv.writer(sink, lineterminator="\n")
    fields = header.split()
    out.writerow(fields)
    for row in rows:
        check(len(row) == len(fields))
        check(all(not isinstance(v, float) or math.isfinite(v) for v in row))
        out.writerow(row)
    return sink.getvalue().encode("utf-8")


def exposure(raw):
    """Summarize repetitions among all slots and show absence separately."""
    check(raw["columns"] == ["writer", "arm", "generation", "available", "rank", "review", "entire"])
    present = {}
    for b, arm, g, ok, rank, review, whole in raw["rows"]:
        check(all(type(k) is int and k in (0, 1) for k in (ok, rank, review, whole)))
        check(whole <= min(rank, review) <= max(rank, review) <= ok)
        check((b, arm, g) not in present)
        present[b, arm, g] = ok, rank, review, whole
    check(len(present) == 156 and raw["counts"] == list(map(sum, zip(*present.values()))))
    for g in range(1, 6):
        for arm in (("shared",) if g == 1 else ARMS):
            for j, cohort in enumerate(COHORTS):
                records = [present[b, arm, g] for b in range(j * 6, (j + 1) * 6)]
                yield [cohort, g, arm, 6, *map(sum, zip(*records))]


def packages(groups):
    out = {}
    for name, size, header, iterator in groups:
        rows = list(iterator)
        check(len(rows) == size, "row count " + name)
        out[name + ".csv"] = csv_bytes(header, rows)
    return out


SAMPLES = {"same": 12 * 108, "other": 12 * 118}
VENUES = {"same": 49, "other": 55}


def early(scope, agreement, submissions):
    checks, boundary, tables = [], [], []
    check(set(scope) == set(agreement) == set(PANELS))
    for name in PANELS:
        n = SAMPLES[name]
        tables.extend(observed_agreement(name, agreement[name], n))
        _, edges = audit.stability(agreement[name], n)
        for arm in ARMS:
            boundary.append([name, arm, n, *(edges.get((arm, k), 0) for k in range(3))])
        caps = scope[name]
        check(caps["pairs"] * 12 == n and caps["venues"] == VENUES[name])
        check(len({d["test"] for d in caps["comparisons"]}) == 32)
        for cap in caps["comparisons"]:
            top, bottom = cap["numerator"], cap["denominator"]
            check(0 <= top <= 4 * bottom and bottom > 0 and cap["absolute_limit"] == top / bottom)
            flag = cap["test"] in LIMITS
            check(cap["insufficient"] == (200 * top < bottom if flag else top == 0))
            checks.append([name, cap["test"], top, bottom, cap["absolute_limit"], flag, cap["insufficient"]])
    return packages([
        ("early_agreement", 324,
         "panel mode source revision menu turns same_action same_ranker same_list same_transfer same_reviewer "
         "episodes four_actions_equal four_reviewers_equal", tables),
        ("last_transfer", 6, "panel arm episodes keep install return", boundary),
        ("early_bounds", 64, "panel test numerator denominator upper_limit minimum_005 insufficient", checks),
        ("offer_counts", 26, "cohort generation arm slots available repeated_rank repeated_review repeated_whole",
         exposure(submissions))])


def trajectories(panel, curves):
    t = scores(curves)
    for arm in ARMS:
        for metric in MODES:
            for g in range(6):
                parts = (metric + suffix for suffix in (".matched", ".displaced", ".withheld", "+", "*", ".end"))
                yield [panel, arm, metric, g, t[metric, arm, g], *(t[k, arm, g] for k in parts)]


def late(scope, results, paths, diag, cells):
    check(all(set(data) == set(PANELS) for data in (scope, results["assessments"], paths["panels"], diag, cells)))
    check(results["draws"] == 50000 and results["percentiles"] == [39, 1250, 48749] and results["unit"] == 384)
    check(paths["columns"] == ["metric", "arm", "generation", "precision_or_difference", "sensitivity"])
    values, curves, partitions, options, changes = [], [], [], [], []
    empty = 0
    claims = dict.fromkeys(GROUPS, True)
    for name in PANELS:
        data = results["assessments"][name]
        check(data["name"] == name and data["writers"] == 12 and 12 * data["pairs"] == SAMPLES[name])
        check(data["venues"] == VENUES[name])
        hits = dict(data["target_hits"])
        check(len(hits) == len(data["target_hits"]) and sum(hits.values()) == data["pairs"])
        check(hits.get(0, 0) == data["empty_targets"])
        empty += data["empty_targets"]
        path = paths["panels"][name]
        values.extend(contrasts(name, data, path, cells[name], scope[name]))
        curves.extend(history(name, path))
        partitions.extend(trajectories(name, path))
        options.extend(decisions(name, diag[name], SAMPLES[name]))
        changes.extend(flow(name, diag[name]))
        for row in data["rows"]:
            claims[row["group"]] &= row["qualifies"]
    check(results["empty_targets"] == empty)
    claims["persistence"] &= claims["history"] and claims["succession"]
    claims["all"] = all(claims.values())
    check(results["judgments"] == claims)
    return packages([
        ("contrasts", 64, "panel group test estimate lower95 upper95 bound_both bound_writers bound_journals "
         "omit_writer_low omit_writer_high omit_journal_low omit_journal_high sensitivity blocks_00_05 blocks_06_11 "
         "absolute_limit insufficient qualifies pairs_positive pairs_zero pairs_negative writers_positive "
         "writers_zero writers_negative journals_positive journals_zero journals_negative", values),
        ("generation_means", 36, "panel arm measure G0 G1 G2 G3 G4 G5 G5_minus_G1 G5_minus_G2", curves),
        ("menu_means", 144, "panel source measure revision mean matched displaced withheld own foreign final_turn",
         partitions),
        ("choices", 324, "panel role mode source turn_or_revision grade n keep missed install_open install bad_install "
         "return_open return bad_return inferior_install inferior_return optimal shortfall hit_change positive "
         "negative zero no_alternative immediate_equal all_equal eligible vote_pairs agree_pairs agree_all "
         "changed_action changed_hits different_vote_flat_hits", options),
        ("transition_summary", 432, "panel role mode source start stop grade subset n errors_before errors_after "
         "unchanged corrected introduced new_error_type", changes)])


def reviewed(key):
    doc = artifact("review.lock", key)
    choice = artifact("routes.lock", doc["routes"])
    check(doc["identical"] is True and doc["episodes"] == doc["verified"] == choice["cases"] == 2712)
    check(doc["checked_digests"] == choice["digests"] and len(choice["digests"]) == 12)
    check(doc["bounds"] == 2712 * 32 and doc["turns"] == 5 and doc["paths_per_case"] == choice["selections"] == 189)
    names = ("scope.json", "agreement.json", "submissions.json")
    check(set(choice["public"]) == set(names))
    parts = [artifact(k, choice["public"][k]) for k in names]
    return doc["routes"], parts


def build(key, initial):
    if initial:
        _, parts = reviewed(key)
        return early(*parts)
    data = artifact("results.lock", key)
    seal = artifact("target.lock", data["targets"])
    check(seal["role"] == "endpoints" and seal["articles"] == 226)
    routes, parts = reviewed(seal["prior"])
    check(routes == data["decisions"])
    deliver(early(*parts), False)
    names = ("outcomes.json", "trajectories.json", "diagnostics.json", "crossed_cells.json")
    check(set(data["public"]) == set(names))
    return late(parts[0], *(artifact(k, data["public"][k]) for k in names))


def deliver(tables, create):
    for name in tables:
        path = ROOT / name
        check(path.resolve() == path and path.parent == ROOT and not path.is_symlink())
        if create:
            check(not path.exists(), "already present")
    for name, data in tables.items():
        if create:
            with (ROOT / name).open("xb") as stream:
                stream.write(data)
        check((ROOT / name).read_bytes() == data)
        print(name, len(data.splitlines()) - 1, digest(data))


def run(args):
    modes = {"--record-scope", "--check-scope", "--record", "--check"}
    check(len(args) == 2 and args[0] in modes and valid(args[1]))
    phase = args[0].endswith("scope")
    if args[0] == "--record-scope":
        check(all(not (ROOT / k).exists() for k in ("target.lock", "results.lock", "outcomes.json")))
    deliver(build(args[1], phase), args[0].startswith("--record"))


if __name__ == "__main__":
    run(sys.argv[1:])
