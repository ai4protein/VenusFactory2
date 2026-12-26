"""Seal the second cohort, verify both development runs and score inherited generators."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from scripts.evidence_lab import evaluate_trial_learning as previous
from scripts.evidence_lab import run_inheritance as run, fetch_replication_titles as source
from scripts.evidence_lab import inheritance_transfer as transfer, score_inheritance as scores
from scripts.evidence_lab import trial_transfer

EXTERNAL = ("panel.json", "results.json", "evaluation.json")
DEPENDENCIES = (*previous.CODE, "fetch_trial_titles", "run_inheritance",
                "evaluate_inheritance", "fetch_replication_titles", "score_inheritance",
                "inheritance_transfer", "run_trial_learning", "memory_panel", "run_memory",
                "run_attribution", "run_feedback")
MODELS = run.policy.ARMS


def guard(base):
    run.check(base.is_dir() and not base.is_symlink(), "Study directory")
    for key in (*EXTERNAL, "analysis.json", "locked.json", "decisions.json", "dispatch.json",
                "inventory.json", "calls"):
        run.check(not (base/key).is_symlink(), "Unsafe archive "+key)


def manifest(base):
    files = [base/k for k in ("inventory.json", "PROTOCOL.md")]
    files += [base.parent/"decision-memory"/k for k in ("development.json", "dispatch.json", "transfer.json")]
    files += [base.parent/"trial-learning"/k for k in ("dispatch.json", "analysis.json", "inventory.json")]
    files += [Path(__file__).with_name(k+".py") for k in sorted(set(DEPENDENCIES))]
    files += [Path(run.policy.__file__).with_name(k+".py") for k in (
        "decision_memory", "feedback_attribution", "generator_inheritance", "trial_learning", "screening")]
    files += [Path(run.earlier.old.runner.desktop.__file__).with_name(k+".py") for k in ("desktop", "accounting")]
    return {p.relative_to(run.ROOT).as_posix(): run.digest(p) for p in files}


def freeze(cache, base=run.BASE):
    guard(base)
    run.check(not any((base/p).exists() for p in (*EXTERNAL, "dispatch.json", "analysis.json",
                                               "calls", "decisions.json", "locked.json")), "Already started")
    inventory = source.build(cache)
    run.check(inventory["topics"] >= 60 and inventory["reviews"] == 6*inventory["topics"],
              "Too few group pairs")
    run.verify(base/"inventory.json", inventory, create=True)
    record = dict(frozen=datetime.now(timezone.utc).isoformat(), inputs=manifest(base))
    run.verify(base/"analysis.json", record, create=True)
    print("Frozen", record["frozen"], run.digest(base/"analysis.json"),
          inventory["topics"], "groups", inventory["reviews"], "reviews", inventory["candidates"], "articles")


def validate(base):
    guard(base)
    item = run.read(base/"analysis.json")
    run.check(item["inputs"] == manifest(base), "Changed materials")
    return datetime.fromisoformat(item["frozen"])


def collect(workers, base=run.BASE):
    # Do not solicit a model until the previous proposal bank is sealed.
    validate(base)
    prior = base.parent/"trial-learning"
    run.verify(prior/"locked.json", run.earlier.old.receipts.fingerprint(prior), create=False)
    run.earlier.collect(prior)
    run.check(not (base/"locked.json").exists(), "Already sealed")
    import os
    run.check(all(os.getenv(k, "local").strip().lower() == "local"
                  for k in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE"))
              and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Desktop only")
    return run.collect(base, complete=run.earlier.old.runner.desktop.request, workers=workers)


def diagnosis(ledger, data, base):
    """Identify how often the cost intervention could alter the prompt, conditional on the path."""
    histories = ledger["histories"]
    summary = {}
    for arm in run.HISTORY:
        records = []
        for g in run.STEPS:
            entries = [histories[f"{c}-{arm}"][g-1] for c in run.CHAINS]
            assigned, induced, refit, costs = 0, 0, 0, Counter()
            for c, current in zip(run.CHAINS, entries, strict=True):
                past = data[c][:3*(g-1)]
                path = histories[f"{c}-{arm}"][:g-1]
                if arm in ("active", "frozen"):
                    # Toggle only the cost assignment on the same complete path.
                    a, b = [run.policy.costs(k, path, past) for k in ("active", "frozen")]
                    assigned += int(a != b)
                if arm == "active":
                    slot = current["slot"]
                    other = histories[f"{c}-frozen"][g-1]["slot"]
                    induced += int(run.read(base/"calls"/(slot+".json"))["prompt"] !=
                                   run.read(base/"calls"/(other+".json"))["prompt"])
                if path:
                    refit += int(path[-1]["after"] != current["before"])
                if not current["error"]:
                    costs.update(dict(zip(trial_transfer.ERRORS, current["costs"], strict=True)))
            records.append(dict(generation=g, statuses=dict(Counter(e.get("action", "failed") for e in entries)),
                changed_generator=sum(e["inherited"] != e["retained"] for e in entries),
                changed_by_refit=refit, changed_during_admission=sum(e["before"] != e["after"] for e in entries),
                retained=sum(e["retained"] is not None for e in entries),
                assignment_different=assigned if arm in ("active", "frozen") else None,
                prompts_different_from_frozen=induced if arm == "active" else None,
                costs_bp=dict(costs)))
        summary[arm] = records
    counts = {}
    for arm in ("all", "shared", *MODELS):
        batch = [r for name, r in ledger["usage"].items() if arm == "all" or name.endswith("-"+arm)]
        usage = {}
        for k in ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
                  "reasoning_output_tokens", "seconds", "reconnections", "https_retry", "cost_usd"):
            values = [r[k] for r in batch if type(r.get(k)) in (int, float, bool)]
            usage[k] = dict(known_sum=sum(values) if values else None, missing=len(batch)-len(values))
        counts[arm] = dict(attempts=len(batch), usage=usage, status={
            k: dict(Counter(str(r.get(k)) for r in batch)) for k in ("error", "version", "actual_model")})
    return dict(usage=counts, stages=summary)


def evaluate(base=run.BASE, *, cache=None, create=False):
    frozen = validate(base)
    run.check((base/"locked.json").is_file(), "Complete development")
    if create:
        run.check(cache is not None and not (base/"evaluation.json").exists(), "Already sealed or no source")
    else:
        run.check((base/"evaluation.json").is_file(), "No evaluation")
    older = base.parent/"trial-learning"
    donors = run.earlier.collect(older)
    ledger = run.collect(base)
    slots = [run.read(p) for p in (base/"calls").glob("*.json")]
    started = min(datetime.fromisoformat(slot["started"]) for slot in slots)
    run.check(started >= frozen and all(
        datetime.fromisoformat(run.read(p)["finished"]) <= started for p in (older/"calls").glob("*.json")),
        "Unsealed chronology")
    inventory = run.read(base/"inventory.json")
    if cache is not None:
        run.check(source.build(cache) == inventory, "Changed inventory")
        rebuild = previous.canonical(source.build(cache, score=True))
        run.check(rebuild["meta"] == inventory, "Changed sources")
        run.verify(base/"panel.json", rebuild, create=create)
    panel = run.read(base/"panel.json")
    run.check(panel["meta"] == inventory and len(panel["rows"]) == inventory["topics"], "Panel shape")
    tables = transfer.analyse(ledger["histories"], donors["histories"], panel["rows"])
    stats = scores.score(tables)
    report = diagnosis(ledger, run.design(base)[1], base)
    results = dict(tables=tables, statistics=stats, diagnostics=report)
    run.verify(base/"results.json", previous.canonical(results), create=create)
    files = [base/k for k in ("analysis.json", "locked.json", "decisions.json", "panel.json", "results.json")]
    files += [older/k for k in ("decisions.json", "locked.json")]
    run.verify(base/"evaluation.json", {p.parent.name+"/"+p.name: run.digest(p) for p in files}, create=create)
    print(stats["panel"]["pairs"], "pairs, 12 contrasts and diagnostics verified")
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_mutually_exclusive_group()
    commands.add_argument("--freeze", type=Path)
    commands.add_argument("--collect", action="store_true")
    commands.add_argument("--open", type=Path)
    commands.add_argument("--verify-source", type=Path)
    cli.add_argument("--workers", type=int, default=1, choices=range(1, 13))
    options = cli.parse_args()
    if options.freeze:
        freeze(options.freeze)
    elif options.collect:
        collect(options.workers)
    else:
        evaluate(cache=options.open or options.verify_source, create=options.open is not None)
