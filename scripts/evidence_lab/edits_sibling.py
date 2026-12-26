"""Where did a change in retained performance arise? Descriptive accounting only."""
from collections import Counter
from scripts.evidence_lab import run_sibling as run


def decompose(actions, old, offered, installed, unit):
    """Use per-path net return as the unit of classification, not each packet."""
    stats = Counter()
    paths = []
    scale = 0
    for action, first, second, final in zip(actions, old, offered, installed, strict=True):
        run.check(action in ("R", "W", "A", "failed"), "Unknown action")
        run.check(len(first) == len(second) == len(final) > 0, "Inconsistent assessment")
        run.check(action != "failed" or first == second, "Unscored failure")
        run.check(final == (second if action == "A" else first), "Installation mismatch")
        delta = sum(second) - sum(first)
        scale += 4*48*unit*len(first)
        paths.append(dict(action=action, offered=delta, retained=delta if action == "A" else 0))
        stats["offered"] += delta
        if action == "failed":
            stats["failed"] += 1
            continue
        stats[action] += 1
        if delta == 0:
            stats["tied_"+action] += 1
            continue
        name = {("A", True): "gained", ("A", False): "accepted_loss",
                ("R", True): "refused_gain", ("R", False): "refused_loss",
                ("W", True): "withdrew_gain", ("W", False): "withdrew_loss"}[action, delta > 0]
        stats[name] += abs(delta)
        stats["n_"+name] += 1
    kept = stats["gained"] - stats["accepted_loss"]
    saved = stats["refused_loss"] + stats["withdrew_loss"]
    forgone = stats["refused_gain"] + stats["withdrew_gain"]
    run.check(kept == stats["offered"] + saved - forgone and
              kept == sum(map(sum, installed)) - sum(map(sum, old)), "Selection accounting")
    return dict(paths=paths, denominator=scale, by_action=dict(stats), proposed=stats["offered"],
                saved=saved, forgone=forgone, retained=kept)


def report(ledger, record, arm):
    items = record["packets_by_rule"]
    result = {}
    for g in range(2, 6):
        parents = [ledger["histories"][f"{p}-{arm}"][g-1]["action"] for p in range(1, 13)]
        baseline = "true" if arm == "local" else arm
        result[str(g)] = decompose(parents, items[f"{baseline}_retained_{g-1}"],
                                   items[f"{arm}_submitted_{g}"], items[f"{arm}_retained_{g}"],
                                   record["unit"])
    return result


def verify(create=False):
    digests = run.read(run.BASE/"assessment.json")
    run.check(all(run.digest(run.BASE/key) == digest for key, digest in digests.items()),
              "Changed assessment")
    seal = run.read(run.BASE/"sealed.json")
    run.check(run.digest(run.BASE/"ledger.json") == seal["ledger.json"], "Changed ledger")
    ledger = run.read(run.BASE/"ledger.json")
    transitions = run.read(run.BASE/"transitions.json")
    comparisons = {}
    for k in ("2021", "2020", "topics", "codes"):
        rows = run.read(run.BASE/(k+".json"))
        comparisons[k] = {a: report(ledger, rows, a) for a in ("true", "sham", "local")}
        for arm in ("true", "sham"):
            for g, step in comparisons[k][arm].items():
                check = transitions[k][arm][g]
                run.check(step["retained"] == check["change"] and
                          step["denominator"] == check["denominator"] and
                          [p["retained"] for p in step["paths"]] == check["by_path"],
                          "Cross-check against action changes")
    run.preserve(run.BASE/"edits.json", comparisons, create)
    print("Revision accounting", run.digest(run.BASE/"edits.json"))
