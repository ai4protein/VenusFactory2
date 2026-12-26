"""Lock methods, reconstruct direct review decisions, then score the untouched panels."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from scripts.evidence_lab import run_direct_review as run
from scripts.evidence_lab import check_direct_review as independent, check_direct_sources
from scripts.evidence_lab import direct_audit, direct_panels, direct_statistics, direct_transfer
from scripts.evidence_lab import direct_mechanisms, direct_reselection


BASE, ROOT = run.BASE, run.ROOT
OUTPUTS = ("development", "fits", "panel", "sources", "results", "summary", "mechanisms", "reselection")
YEARS = ("2023", "2022")


def confirm(name, obj, create):
    run.verify(BASE/(name+".json"), json.loads(json.dumps(obj, allow_nan=False)), create=create)


def methods():
    modules = ("direct_mechanisms", "direct_reselection", "check_direct_review", "check_direct_sources", "direct_audit", "direct_controls",
               "direct_panels", "direct_statistics", "direct_transfer", "evaluate_direct_review",
               "trial_citations", "relish_corpus", "score_trial_learning", "fetch_trial_titles",
               "fetch_replication_titles", "attribution_corpus", "mesh_panel", "passage_panel",
               "review_archive")
    files = [Path(__file__).with_name(m+".py") for m in modules]+[BASE/"dispatch.json", BASE/"MECHANISMS.md"]
    archive = BASE/"acquisition"
    for year in YEARS:
        selected = sorted((archive/year).iterdir())
        if not selected or any(not f.is_file() or f.is_symlink() for f in selected):
            raise ValueError("Incomplete acquisition archive")
        files += selected
    return {**run.inputs(), **{p.relative_to(ROOT).as_posix():run.digest(p) for p in files}}


def seal(folder):
    if any((BASE/(name+".json")).exists() for name in (*OUTPUTS, "methods", "evaluation")):
        raise ValueError("Already locked or exposed")
    hashes = methods()
    inventory = direct_panels.build(folder, score=False)
    run.check(set(inventory) == set(YEARS), "Require both cohorts")
    run.check(hashes == methods(), "Methods changed during inventory")
    stamp = dict(utc=datetime.now(timezone.utc).isoformat(), hashes=hashes, inventory=inventory)
    confirm("methods", stamp, True)
    print("Methods sealed", run.digest(BASE/"methods.json"))


def prepare(create=False):
    stamp = run.read(BASE/"methods.json")
    run.check(stamp["hashes"] == methods(), "Methods changed")
    run.check((BASE/"locked.json").is_file() and (BASE/"decisions.json").is_file(), "Finish generation")
    ledger = run.collect()
    plan, batches, calibration = run.direct_pairs.design()
    development = direct_audit.audit(ledger, batches)
    confirm("development", development, create)
    fits = direct_transfer.fit(ledger["histories"], calibration)
    prior, train = independent.historical({year: run.read(ROOT/name)["rows"]
                                           for year, (name, _) in run.direct_pairs.SOURCES.items()})
    run.check(prior == plan["prior"], "Different historical prior")
    suppliers = independent.check_fits(ledger["histories"], fits, train)
    confirm("fits", fits, create)
    replay = direct_reselection.refit(ledger["histories"], batches, calibration)
    confirm("reselection", replay, create)
    lines = ["methods", "locked", "decisions", "development", "fits", "reselection"]
    confirm("frozen", {k:run.digest(BASE/(k+".json")) for k in lines}, create)
    print("Frozen before scoring", run.digest(BASE/"frozen.json"), flush=True)
    return stamp, plan, fits, suppliers, replay, ledger["histories"]


def verify_panel(panel, inventory):
    run.check(set(panel) == set(YEARS), "Changed coverage")
    for year in YEARS:
        run.check(panel[year]["meta"] == inventory[year], "Inventory changed")
        run.check(len(panel[year]["rows"]) >= 60, "Too few citation groups")


def evaluate(folder=None, *, create=False):
    if create and (folder is None or (BASE/"evaluation.json").exists()):
        raise ValueError("No cache or already sealed")
    stamp, plan, fits, suppliers, replay, histories = prepare()
    if folder is not None:
        run.check(direct_panels.build(folder, score=False) == stamp["inventory"], "Source changed")
        panel = direct_panels.build(folder, score=True)
        verify_panel(panel, stamp["inventory"])
        confirm("panel", panel, create)
        audit = check_direct_sources.verify(folder, panel)
        confirm("sources", audit, create)
    panel = run.read(BASE/"panel.json")
    verify_panel(panel, stamp["inventory"])
    results, stats, checks, extra = {}, {}, {}, {}
    for year in YEARS:
        rows = panel[year]["rows"]
        primary = direct_transfer.assess(int(year), rows, plan, fits)
        summary = direct_statistics.evaluate(primary)
        audited = independent.verify(int(year), rows, plan["prior"], suppliers, fits, primary)
        count = independent.verify_statistics(primary, summary)
        run.check(count == 15, "Incomplete contrast set")
        checks[year] = dict(audited, comparisons=count)
        results[year], stats[year] = primary, summary
        samples = [run.direct_pairs.episodes(int(year), row, plan) for row in rows]
        extra[year] = direct_mechanisms.analyse(int(year), rows, plan, fits, histories, primary)
        extra[year]["reselection"] = direct_reselection.assess(replay, samples, primary)
        print(year, summary["criteria"], audited, flush=True)
    decision = direct_statistics.joint(stats)
    confirm("results", results, create)
    confirm("mechanisms", extra, create)
    confirm("summary", dict(years=stats, checks=checks, joint=decision), create)
    run.check(stamp["hashes"] == methods(), "Methods changed during scoring")
    receipt = {k:run.digest(BASE/(k+".json")) for k in ("frozen", *OUTPUTS)}
    confirm("evaluation", receipt, create)
    print("Joint", decision, run.digest(BASE/"evaluation.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    option = parser.add_mutually_exclusive_group()
    option.add_argument("--seal", type=Path, help="freeze implementation and unscored inventories")
    option.add_argument("--freeze", action="store_true", help="freeze fits and development histories")
    option.add_argument("--open", type=Path, help="score from a complete local cache after both locks")
    option.add_argument("--verify-source", type=Path, help="check the original local bibliographies")
    args = parser.parse_args()
    if args.seal:
        seal(args.seal)
    elif args.freeze:
        prepare(True)
    else:
        evaluate(args.open or args.verify_source, create=args.open is not None)
