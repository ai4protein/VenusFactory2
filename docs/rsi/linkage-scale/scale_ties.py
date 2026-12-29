"""Descriptive diagnostics only. No replacement policy or change in eligibility.
Requires the adjacent independent scale_recount.py. No study code is imported.
"""

import json
from pathlib import Path
import runpy
from collections import Counter


def observation(check, table, wave):
    start = 20 + 96 * wave
    state = check["adaptation"](table, range(start, start + 16))
    counts = Counter()
    journals = Counter()
    for j in range(start + 16, start + 96):
        origin, audit, approval, _ = table[j]
        options = check["offers"](origin)
        selection = check["choose_methods"](options, origin, audit, state)
        first = check["selector_views"](options, selection, approval, 0)
        second = check["selector_views"](options, selection, approval, 1)
        eight = [individual[1] for individual in approval]
        exact = []
        for strategy in selection:
            observations = [
                eight[opts[chosen]] for opts, chosen in zip(options, strategy, strict=True)
            ]
            exact.append([sum(observations[i : i + 6]) for i in range(0, 24, 6)])
        current = Counter()
        for opts in check["offers"](first):
            if len(opts) < 3:
                continue
            current["eligible"] += 1
            keeper, challenger, old = opts

            def gap(a):
                return check["average"](check["difference"](second[a], second[keeper]))

            d = gap(old)
            if d == 0:
                current["tied"] += 1
                if len(set(eight)) == 1:
                    reason = "all_eight_method_values_equal"
                elif exact[old] == exact[keeper]:
                    reason = "varied_method_values_but_equal_stratum_sums"
                elif sum(exact[old]) == sum(exact[keeper]):
                    reason = "different_stratum_sums_same_total"
                else:
                    reason = "tie_only_after_stratum_or_gain_rounding"
            elif d < 0:
                reason = "return_below_keep"
            elif d > gap(challenger):
                reason = "return_chosen"
            elif d == gap(challenger):
                reason = "positive_return_tied_install_preferred"
            else:
                reason = "positive_return_install_higher"
            current[reason] += 1
        counts.update(current)
        journals.update(current.keys())
    return dict(slots=dict(counts), components=dict(journals))


def run():
    here = Path(__file__).resolve().parent
    audit = runpy.run_path(str(here / "scale_recount.py"))
    check = audit["require"]
    previous = json.loads((here / "recount.json").read_bytes())
    rows, report, hashes = audit["early_only"](here.parents[2])
    check(previous["public_input_sha256"] == hashes, "changed public inputs")
    model = audit["fit"](rows)
    check(model == report["coefficients"], "fit")
    table = audit["reconstruct_scores"](rows, model)
    check(audit["sha"](audit["raw"](table)) == report["origin"], "early rank table")
    waves = [observation(audit, table, w) for w in range(4)]
    summary = {}
    for dim in ("slots", "components"):
        result = Counter()
        for wave in waves:
            result.update(wave[dim])
        summary[dim] = dict(result)
    c = summary["slots"]
    official = previous["screen"]["approval"]["decisions"]
    check(c["eligible"] == official["restore_eligible"], "eligible")
    check(c["return_chosen"] == official.get("choice_2", 0), "return count")
    check(
        c["tied"]
        == sum(
            c[k]
            for k in (
                "all_eight_method_values_equal",
                "varied_method_values_but_equal_stratum_sums",
                "different_stratum_sums_same_total",
                "tie_only_after_stratum_or_gain_rounding",
            )
            if k in c
        ),
        "tie partition",
    )
    check(
        sum(v for k, v in c.items() if k not in ("eligible", "tied")) == c["eligible"], "partition"
    )
    return dict(
        scope="Descriptive decomposition of second-anchor approval decisions only",
        units="Published per-query millionths before averaging over six choices per stratum",
        early_rank_digest=report["origin"],
        by_wave=waves,
        overall=summary,
    )


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
