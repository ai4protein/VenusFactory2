"""Run the fixed LINEAR comparison. Seal all lineages before revealing evaluation periods."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path

from .inference import summarize
from .investigator import diagnostic, predict, train
from .observations import CATALOG, PINS, load_observations, read, require, sha, write

PLAN = "a4c82f2f8d4e50852a081200a85dd069a9bc6f8b2f57cbea35fa1f1c0d4543a8"
SPLIT = "a7d55bfaa0c5698ed3a362f7a19542b84f2c06ceb3648938619ea06c503785fd"
WIDTHS = {"updated": 1, "frozen": 1, "permuted": 15, "uniform": 3, "parent": 1, "fixed_parent": 1, "base": 1}


def reference(catalogue, allowed):
    """Parse log-period only for approved IDs. Never give an agent a catalogue handle."""
    require(sha(catalogue) == PINS[CATALOG], "Unpinned reference")
    result = {}
    with gzip.open(catalogue, "rt", encoding="ascii") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            uid = int(line.rsplit(maxsplit=1)[1])
            if uid in allowed:
                ref = 10 ** float(line.split()[6])
                require(math.isfinite(ref) and ref > 0 and uid not in result, "Invalid reference")
                result[uid] = ref
    require(set(result) == allowed, "Missing catalogue reference")
    return result


def only(records, keys):
    return {i: records[i] for i in keys}


def sources():
    plan = Path(__file__).resolve().parents[3] / "docs/rsi/LINEAR_RQ3.md"
    require(hashlib.sha256(plan.read_text(encoding="utf-8").encode()).hexdigest() == PLAN, "Changed protocol")
    return {
        p.name: hashlib.sha256(p.read_text(encoding="utf-8").encode()).hexdigest()
        for p in sorted(Path(__file__).parent.glob("*.py"))
    }


def seal(catalogue, measurements, destination):
    """Emit an auditable history, an adaptation trace and a pre-reveal prediction ledger."""
    require(sha(measurements / "split.json") == SPLIT, "Unregistered split")
    rows, curves = load_observations(measurements)
    destination.mkdir(mode=0o700)
    known = reference(catalogue, {i for row in rows for i in row[:72]})
    records = [train(s[:72], only(curves, s[:72]), only(known, s[:72])) for s in rows]
    write(destination / "history.json", records)
    # Freeze all policy trajectories before adaptation. Test labels are never used here.
    adaptation = reference(catalogue, {i for row in rows for i in row[72:88]})
    predictions = [
        predict(record, s[72:88], s[88:], only(curves, s[72:]), only(adaptation, s[72:88]))
        for s, record in zip(rows, records, strict=True)
    ]
    write(destination / "predictions.json", predictions)
    write(destination / "failures.json", {str(uid): c["failure"] for uid, c in curves.items() if "failure" in c})
    manifest = {
        "study": "linear-rq3-v1",
        "protocol": PLAN,
        "code": sources(),
        "observations": read(measurements / "manifest.json"),
        "outputs": {name: sha(destination / name) for name in ("history.json", "predictions.json", "failures.json")},
    }
    write(destination / "seal.json", manifest)
    return sha(destination / "seal.json")


def verified(catalogue, measurements, folder, checksum):
    require(sha(folder / "seal.json") == checksum, "Seal mismatch")
    manifest = read(folder / "seal.json")
    require(
        manifest["study"] == "linear-rq3-v1" and manifest["code"] == sources() and manifest["protocol"] == PLAN,
        "Analysis program or protocol changed",
    )
    require(
        sha(measurements / "split.json") == SPLIT and manifest["observations"] == read(measurements / "manifest.json"),
        "Observation mismatch",
    )
    rows, curves = load_observations(measurements)
    require(
        manifest["outputs"] == {k: sha(folder / k) for k in ("history.json", "predictions.json", "failures.json")},
        "Altered or incomplete seal",
    )
    require(
        read(folder / "failures.json") == {str(i): x["failure"] for i, x in curves.items() if "failure" in x},
        "Missing failed stars",
    )
    history, forecast = read(folder / "history.json"), read(folder / "predictions.json")
    training = reference(catalogue, {uid for r in rows for uid in r[:88]})
    for row, trace, submission in zip(rows, history, forecast, strict=True):
        require(trace == train(row[:72], only(curves, row[:72]), only(training, row[:72])), "History replay failed")
        fresh = predict(trace, row[72:88], row[88:], only(curves, row[72:]), only(training, row[72:88]))
        require(submission == fresh, "Adaptation or sealed prediction mismatch")
    return history, forecast


def score_lineage(submission, refs):
    """Keep every object and distinct control trial. The average never picks the best shift."""
    ids = submission["evaluation"]
    require(len(ids) == len(set(ids)) == 40 and set(ids) == set(refs), "Missing evaluation object")
    outputs = []
    strict = {arm: [] for arm in WIDTHS}
    harmonic = {arm: [] for arm in WIDTHS}
    require(len(submission["generations"]) == 4, "Missing generation")
    for g, run in enumerate(submission["generations"]):
        require(run["generation"] == g and run["arms"].keys() == WIDTHS.keys(), "Wrong arms")
        outcomes = {}
        for solver, values in run["days"].items():
            outcomes[solver] = [diagnostic(p, refs[i]) for i, p in zip(ids, values, strict=True)]
        for arm, solvers in run["arms"].items():
            require(len(solvers) == WIDTHS[arm], "Invalid trial count")
            observations = [label for solver in solvers for label in outcomes[solver]]
            n = len(ids) * len(solvers)
            strict[arm].append(observations.count("hit") / n)
            harmonic[arm].append(sum(v in ("hit", "half", "twice") for v in observations) / n)
        outputs.append({"arms": run["arms"], "outcomes": outcomes})
    return strict, harmonic, {"ids": ids, "generations": outputs}


def score(catalogue, measurements, folder, checksum, destination):
    require(not destination.exists(), "Supply a fresh output directory")
    history, forecasts = verified(catalogue, measurements, folder, checksum)
    ids = {i for row in forecasts for i in row["evaluation"]}
    require(len(ids) == 1600, "Repeated held-out object")
    destination.mkdir(mode=0o700)
    # First point where an evaluation log-period is requested.
    refs = reference(catalogue, ids)
    results = [score_lineage(record, only(refs, record["evaluation"])) for record in forecasts]
    strict, harmonic, outcomes = map(list, zip(*results, strict=True))
    write(destination / "outcomes.json", outcomes)
    write(destination / "strict.json", strict)
    write(destination / "harmonic.json", harmonic)
    result = summarize(strict)
    means = result["raw_means"]
    result["gain_over_base"] = [v - means["base"][0] for v in means["updated"]]
    result["harmonic_means"] = {k: [sum(s[k][g] for s in harmonic) / len(harmonic) for g in range(4)] for k in WIDTHS}
    result["promotions"] = [sum(bool(r["evolving"]["steps"][g]["adopted"]) for r in history) for g in range(3)]
    result["menu_different_from_founder"] = [
        sum(r["evolving"]["states"][g]["menu"] != r["fixed"]["states"][g]["menu"] for r in history) for g in range(4)
    ]
    result["objects"] = {"history": 2880, "adaptation": 640, "held_out": len(refs)}
    result["seal"] = checksum
    write(destination / "summary.json", result)
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    for name in ("seal", "score"):
        parser = sub.add_parser(name)
        parser.add_argument("catalogue", type=Path)
        parser.add_argument("observations", type=Path)
        parser.add_argument("ledger", type=Path)
        if name == "score":
            parser.add_argument("checksum")
            parser.add_argument("output", type=Path)
    args = cli.parse_args()
    inputs = (args.catalogue, args.observations, args.ledger)
    if args.action == "seal":
        print(seal(*inputs))
    else:
        print(json.dumps(score(*inputs, args.checksum, args.output), indent=2))


if __name__ == "__main__":
    main()
