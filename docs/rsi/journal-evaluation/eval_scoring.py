"""Read only locked numerical decisions and verified terminal outcomes. Reconstruct all totals twice."""

import sys

import eval_archive as files
import eval_diagnostics
import eval_inputs as ei
import eval_journal
import eval_alt_sampling as resample
from eval_alt_ranks import identical
import eval_alt_values as alternate
import eval_strata
import eval_scores as pricing
import scale_effects
from transport import digest, need


def scorecard(targets, scope, histories, truth, read, groups, draws=None, progress=None):
    """No file access except via the already authorized choice reader."""
    guard = eval_diagnostics.Audit(targets, histories, scope)
    menus = read("menus.jsonl")
    need(set(truth) == set(targets) and tuple(row["unit"] for row in menus) == targets)
    books, checks = {}, {}
    for menu in menus:
        j = menu["unit"]
        books[j] = pricing.prices(menu, truth[j])
        checks[j] = alternate.Counterfactuals(menu, truth[j])
        identical(books[j].references, checks[j].references, "reference prices")
        identical(books[j].singles, checks[j].singles, "single method prices")
    all_points = []
    assigned = []
    yield (
        "ranks.json",
        dict(
            queries=4, methods=list(pricing.retrieval.NAMES), rows=[[j, truth[j]] for j in targets]
        ),
    )
    for b in ei.BLOCKS:
        choices = read(f"choices_{b}.jsonl")
        all_ratings = read(f"ratings_{b}.jsonl")
        raw = []
        point_row = []
        for j, data, ratings in zip(targets, choices, all_ratings, strict=True):
            need(data["unit"] == ratings["unit"] == j and data["block"] == ratings["block"] == b)
            offered = data["arms"]
            observed = ratings["arms"]
            evaluated, points = pricing.component(books[j], offered, observed, scope)
            alternate.check(checks[j], offered, evaluated, points, scope)
            guard.add(b, books[j], offered, observed, evaluated, points)
            raw.append(dict(unit=j, block=b, arms=evaluated))
            point_row.append(points)
            assigned.append(dict(block=b, unit=j, differences=points))
        all_points.append(point_row)
        yield f"utilities_{b}.jsonl", raw
        if progress:
            progress(b)
    diagnostic = guard.summarize(books, read("authority.json"), read("omissions.json"))
    if draws is None:
        need(targets == ei.IDS)
        estimates = scale_effects.estimate(all_points, scope)
        audit = resample.verify(all_points, scope, estimates)
    else:
        # A reduced resampling count is only accepted for a synthetic small example.
        need(1 < len(targets) < 104 and not set(targets).intersection(ei.IDS))
        estimates = scale_effects.summarize(all_points, scope, draws)
        audit = resample.verify(all_points, scope, estimates, draws)
    groups = eval_strata.summarize(all_points, groups, targets)
    yield "points.jsonl", assigned
    yield "estimates.json", estimates
    yield "deletions.json", audit
    yield "subgroups.json", groups
    for name, values in diagnostic.items():
        yield ("exposure" if name == "authority" else name) + ".json", values


def read(name):
    need(name in files.CHOICES)
    p = ei.HOME / name
    return files.table(p) if name.endswith(".jsonl") else ei.blind.load(p)


def progress(b):
    print("priced and reconstructed block", b, flush=True)


def run(key, check):
    if not check:
        files.absent(files.FINAL)
    scope, truth = eval_journal.final_inputs(key)
    frozen = files.fixed(files.OPTIONS)
    histories = ei.read_authors(scope)
    strata = eval_strata.assigned()
    rows = scorecard(ei.IDS, scope, histories, truth, read, strata, progress=progress)
    # Materialize all verified payloads first. Never publish a partial inference.
    content = {}
    for name, item in rows:
        need(name in files.MEASURES and name not in content)
        content[name] = files.payload(name, item)
    need(set(content) == set(files.MEASURES))
    need(files.file_hash(files.TERMINAL) == key and files.protocol() == scope)
    need(frozen == files.fixed(files.OPTIONS))
    need(eval_journal.final_inputs(key) == (scope, truth))
    for name, blob in content.items():
        files.deposit(ei.HOME / name, blob, check)
    findings = ei.blind.load(ei.HOME / "estimates.json")
    n = len(ei.IDS)
    estimates = findings["estimable"]
    result = dict(
        scope=scope,
        terminal=key,
        method=files.file_hash(files.PROTOCOL),
        receipts=files.fixed(files.RESULTS),
        family=57,
        estimated=estimates,
        blocks=8,
        journals=n,
        query_scores=4 * 8 * n * 5,
        paired_numerators=n * 8 * estimates,
        reconstructed=True,
        repeated_sampling=50000,
        passed=sum(r["passes"] for r in findings["effects"].values()),
        decision=findings["decision"],
        usage=files.file_hash(files.RESOURCES),
    )
    need(findings["draws"] == 50000 and findings["seed"] == 729053)
    need(result["receipts"] == {k: digest(v) for k, v in content.items()})
    token = files.receipt(files.FINDINGS, result, check)
    print("verified", scope, token, "directional", result["passed"], "of", estimates)
    print("base", findings["decision"]["base"]["sustained"], "joint", findings["decision"]["joint"])


if __name__ == "__main__":
    args = sys.argv[1:]
    ei.blind.prevent_private()
    if len(args) != 2 or args[0] not in ("--score", "--check"):
        raise SystemExit("Use --score or --check with the terminal receipt digest")
    run(args[1], args[0] == "--check")
