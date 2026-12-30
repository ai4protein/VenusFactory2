"""Evaluate a new 232-journal sample using the frozen four-round estimands."""

import external_protocol as p

# isort: split
# The preceding module registers the frozen evaluators before import.
import eval_alt_sampling as resampling
import eval_alt_values as alternate
import eval_diagnostics as diagnostics
import eval_scores as pricing
import eval_strata
import scale_effects
from eval_alt_ranks import identical
from external_protocol import inputs as ei
from external_protocol import need


def strata(tags):
    need(len(tags) == p.TOTAL)
    groups = {
        key: []
        for key in ("represented", "outside_fit_and_writing", "strict_year", "boundary_tie", "outside_and_strict")
    }
    for j in p.TARGETS:
        last, tie = tags[j]
        need(last in ("fit", "authoring", "reserved", "prior_late"))
        need(type(tie) is int and tie in (0, 1))
        represented = last in ("fit", "authoring")
        groups["represented" if represented else "outside_fit_and_writing"].append(j)
        groups["boundary_tie" if tie else "strict_year"].append(j)
        if not represented and not tie:
            groups["outside_and_strict"].append(j)
    return groups


def sensitivity(values, tags):
    """Translate only the two arithmetic partition names inherited from the earlier study."""
    groups = strata(tags)
    # In this sample all journals occurred in the prior roster. The distinction
    # of interest is representation in the earlier fit and four writing waves.
    names = {
        "represented": "previous",
        "outside_fit_and_writing": "first_seen",
        "outside_and_strict": "first_seen_strict_year",
    }
    mapped = {names.get(k, k): v for k, v in groups.items()}
    summaries = eval_strata.summarize(values, mapped, p.TARGETS)
    return {k: summaries[names.get(k, k)] for k in groups}


def evaluate(authors, truth, read, tags):
    panels = read("menus.jsonl")
    need(tuple(m["unit"] for m in panels) == p.TARGETS and tuple(truth) == p.TARGETS)
    census = diagnostics.Audit(p.TARGETS, authors, 4)
    cache, alt = {}, {}
    for entry in panels:
        j = entry["unit"]
        cache[j] = pricing.prices(entry, truth[j])
        alt[j] = alternate.Counterfactuals(entry, truth[j])
        identical(cache[j].references, alt[j].references, "comparator utilities")
        identical(cache[j].singles, alt[j].singles, "individual utilities")
    yield (
        "ranks.json",
        {"queries": 4, "methods": list(pricing.retrieval.NAMES), "rows": [[j, truth[j]] for j in p.TARGETS]},
    )
    points, entries = [], []
    for b in ei.BLOCKS:
        actions = read(f"choices_{b}.jsonl")
        ratings = read(f"ratings_{b}.jsonl")
        block, utilities = [], []
        for j, acts, scores in zip(p.TARGETS, actions, ratings, strict=True):
            need(acts["unit"] == j == scores["unit"] and acts["block"] == b == scores["block"])
            path, comparison = pricing.component(cache[j], acts["arms"], scores["arms"], 4)
            alternate.check(alt[j], acts["arms"], path, comparison, 4)
            census.add(b, cache[j], acts["arms"], scores["arms"], path, comparison)
            utilities.append({"unit": j, "block": b, "arms": path})
            block.append(comparison)
            entries.append({"unit": j, "block": b, "differences": comparison})
        points.append(block)
        yield f"utilities_{b}.jsonl", utilities
        print("double-scored", b, flush=True)
    need(len(entries) == 1856)
    facts = census.summarize(cache, read("authority.json"), read("omissions.json"))
    yield "points.jsonl", entries
    stats = scale_effects.estimate(points, 4)
    need((stats["estimable"], stats["family"], stats["draws"], stats["seed"]) == (53, 57, 50000, 729053))
    independent = resampling.verify(points, 4, stats)
    yield "estimates.json", stats
    yield "deletions.json", independent
    yield "subgroups.json", sensitivity(points, tags)
    for name, value in facts.items():
        yield ("exposure" if name == "authority" else name) + ".json", value
