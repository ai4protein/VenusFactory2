"""Seal or reproduce review inheritance from local caches or the archived numbers."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from scripts.evidence_lab import check_review_transfer, review_audit, review_panel
from scripts.evidence_lab import review_transfer as study

run, transfer = study.run, study.transfer
BASE, ROOT = run.BASE, run.ROOT
canonical = transfer.review.study.earlier.previous.canonical
SOURCES = {"archive.jsonl": "requests.jsonl", "titles.jsonl": "metadata.jsonl",
           "index09.jsonl": "index09/metadata.jsonl"}


def validate():
    plan = run.read(BASE/"plan.json")
    fixed = [BASE/"TRANSFER.md", BASE/"dispatch.json", BASE.parent/"passage-transfer"/"panel.json",
             BASE.parent/"generator-inheritance"/"decisions.json"]
    run.check(plan["sha"] == {f.relative_to(ROOT).as_posix(): run.digest(f) for f in fixed}, "Changed plan")
    run.check(run.digest(BASE/"TRANSFER.md") == "6872d333669abc6aace1a2c7874d009f3b0b9f10e250735f039fd56ca92144ae",
              "Changed transfer criteria")
    run.check((BASE/"locked.json").is_file() and (BASE/"decisions.json").is_file(), "Finish generation first")


def methods():
    modules = ("evaluate_review_inheritance", "review_transfer", "check_review_transfer", "review_audit",
               "review_panel", "review_archive", "fetch_review_index", "fetch_mesh_records",
               "fetch_passage_titles", "passage_panel", "mesh_panel", "relish_corpus", "trial_citations",
               "attribution_corpus", "score_trial_learning", "withdrawal_value")
    files = [Path(__file__).with_name(k+".py") for k in modules]
    files += [BASE/"plan.json", Path(__file__).with_name("review_headroom.py")]
    return {p.relative_to(ROOT).as_posix(): run.digest(p) for p in files}


def seal(folder=None, *, create=False):
    path = BASE/"methods.json"
    if create:
        run.check(folder is not None and not path.exists() and not (BASE/"panel.json").exists()
                  and not (BASE/"results.json").exists(), "Existing outcome or lock")
        value = dict(utc=datetime.now(timezone.utc).isoformat(), methods=methods(),
                     logs={k: run.digest(folder/v) for k, v in SOURCES.items()})
        run.verify(path, value, create=True)
    lock = run.read(path)
    run.check(lock["methods"] == methods(), "Changed methods")
    expected = {k: run.digest(folder/v if folder else BASE/k) for k, v in SOURCES.items()}
    run.check(lock["logs"] == expected, "Changed acquisition log")
    print("Methods", run.digest(path), flush=True)


def inputs():
    files = [BASE/k for k in ("methods.json", "locked.json", "decisions.json", *SOURCES)]
    return {**methods(), **{p.relative_to(ROOT).as_posix(): run.digest(p) for p in files}}


def project(folder, create):
    if folder is None:
        run.check(not create, "Cache required to open transfer")
        return
    for name, rel in SOURCES.items():
        path = BASE/name
        data = (folder/rel).read_bytes()
        if create and not path.exists():
            with path.open("xb") as stream:
                stream.write(data)
        run.check(path.read_bytes() == data and data, "Changed metadata receipts")
    panel = canonical(review_panel.build(folder))
    run.verify(BASE/"panel.json", panel, create=create)


def evaluate(folder=None, *, create=False):
    validate()
    seal(folder)
    if create:
        run.check(not (BASE/"evaluation.json").exists(), "Already sealed")
    ledger = run.collect()
    report = review_audit.audit(ledger, run.design()[1])
    run.verify(BASE/"development.json", canonical(report), create=create)
    previous = run.prior.collect(run.prior.BASE)
    bank = study.offers(previous["histories"])
    data = run.read(BASE.parent/"passage-transfer"/"panel.json")
    calibration = data["train"]+data["test"]
    histories = ledger["histories"]
    fits = study.calibration(calibration, bank, histories)
    run.verify(BASE/"fits.json", canonical(fits), create=create)
    project(folder, create)
    panel = run.read(BASE/"panel.json")
    results = {}
    for endpoint in ("expert", "index09"):
        rows = panel[endpoint]["rows"]
        run.check(len(rows) == panel[endpoint]["meta"]["groups"], "Count mismatch")
        result = study.assess(rows, bank, fits)
        check_review_transfer.check(histories, previous["histories"], calibration, rows, result)
        results[endpoint] = result
        print(endpoint, len(rows), "groups", result["criteria"], flush=True)
    run.verify(BASE/"results.json", canonical(results), create=create)
    outputs = {k: run.digest(BASE/k) for k in ("development.json", "fits.json", "panel.json", "results.json")}
    run.verify(BASE/"evaluation.json", dict(inputs=inputs(), outputs=outputs), create=create)
    print("Verified", run.digest(BASE/"evaluation.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--seal", type=Path, help="freeze methods and acquisition receipts before scoring")
    group.add_argument("--open", type=Path, help="seal scores using a complete local cache")
    group.add_argument("--verify-source", type=Path, help="rebuild both panels using local caches")
    args = parser.parse_args()
    if args.seal:
        seal(args.seal, create=True)
    else:
        evaluate(args.open or args.verify_source, create=args.open is not None)
