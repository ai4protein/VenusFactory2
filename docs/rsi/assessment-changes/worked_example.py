"""Run the complete evaluation on fictional articles and programs in a temporary directory."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import editions as e
from editions import need, pack
import action_changes
import check_separation
import fictional
import forecast_ledger as ledger
import last_events
import last_review
import monthly
import public_scores
import readback
import report_scores
import separation
import target_changes


def updates(path, episodes, policies, labels=None):
    digest = hashlib.sha256()
    counts = last_events.Counts()
    for i, (episode, (record, _)) in enumerate(zip(episodes, ledger.stream(path), strict=True)):
        primary = last_review.one_paper(episode, policies[0], record, False)
        other = last_review.one_paper(episode, policies[1], record, True)
        need(pack(primary) == pack(other))
        digest.update(pack([i, primary]))
        counts.include(i, primary, None if labels is None else labels[i])
    return digest.hexdigest(), counts


def exercise(path):
    dates, assignment, initial, episodes = fictional.new_cases()
    programs = fictional.rules()
    policies = ledger.check_keys(programs)
    months, exclude, sample = fictional.observed.dependency(dates, assignment, episodes)
    trial = e.document(e.HERE/"forecast_simulation.json")
    need(trial["synthetic"] is True and trial["requests"] == 0 and sample == trial["sample"])
    forecast = ledger.create(path, episodes, programs)
    need(forecast == trial["projection"] == ledger.replay(path, episodes, programs, forecast))
    print("Simulated forecast replay", forecast["counts"], flush=True)
    items = separation.comparisons()
    bounds = separation.calculate(separation.read_predictions(path, forecast, items), months, items)
    proof, counts = updates(path, episodes, policies)
    print("Simulated pre-outcome checks", len(bounds["tests"]), proof, flush=True)

    flags = target_changes.targets(dates, assignment, initial, fictional.synthetic)
    moves = action_changes.Switches()
    raw = report_scores.checked_rows(path, forecast, flags, moves)
    series = monthly.aggregate(raw, flags, months, exclude)
    totals = monthly.total(series[str(i)] for i in range(monthly.MONTHS))
    tables, transitions = monthly.export(series), moves.audit(totals)
    reports = public_scores.reproduce(tables, transitions, sample)
    result, histories = (json.loads(reports[k]) for k in ("statistics.json", "trajectories.json"))
    readback.check(tables, sample, sum(flags), result, histories, transitions, reports["scores.csv"])
    need(check_separation.compare(bounds, result) == 50)
    verified, costs = updates(path, episodes, policies, labels=flags)
    need(proof == verified and counts.exposure() == costs.exposure())
    need(last_events.verify(costs.table(), counts.exposure()) == 528)
    artifacts = dict(reports, cells=tables, actions=pack(transitions), bounds=pack(bounds), feedback=costs.table())
    return e.sha(pack({k:e.sha(v) for k, v in artifacts.items()}))


if __name__ == "__main__":
    need(__debug__ and len(sys.argv) == 2, "Supply a scratch directory outside the checkout.")
    sys.addaudithook(e.offline)
    parent = Path(sys.argv[1]).resolve(strict=True)
    need(parent.is_dir() and not parent.is_relative_to(e.ROOT))
    with tempfile.TemporaryDirectory(prefix="vf2-simulation-", dir=parent) as folder:
        base = Path(folder)
        need(base.resolve() == base and base.parent == parent and base.name.startswith("vf2-simulation-"))
        print("Simulated output SHA-256", exercise(base/"fictional.jsonl"))
