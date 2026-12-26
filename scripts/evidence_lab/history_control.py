"""Remove the previous trial descriptions while preserving the evolving policy state."""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path

from verify_series import BASE, check, digest, engine, load_external, notebook, replay, verify_table
from agent.scientist.evidence_lab import prompts


def prepare(topic, rows, prior):
    cutoff = engine.SCHEDULE[len(prior)][0]
    summary = engine.profile([r for r in rows if r.year < cutoff])
    return prompts.prompt("scientist", topic, summary, [], {"active_policy": prior[-1]["active"]})


def attempt(path, prompt):
    path.mkdir(parents=True, exist_ok=False)
    data = {"stage": "scientist", "requested": notebook.MODEL, "route": "desktop"}
    try:
        notebook._call(path, "scientist", prompt, None, data)
    except Exception as error:
        notebook._store(path / "failed.json", {"type": type(error).__name__})


def advance(topic, rows, prior, path, run):
    prompt = prepare(topic, rows, prior)
    if run:
        attempt(path, prompt)
    receipt = json.loads((path / "usage.json").read_text())
    check((path / "request.txt").read_bytes() == (prompt + "\n").encode(), "Unexpected request")
    check(receipt["prompt_sha256"] == digest(prompt.encode()), "Prompt digest mismatch")
    check(receipt["requested"] == notebook.MODEL and receipt["route"] == "desktop", "Wrong route")
    parent = prior[-1]["active"]
    result = dict(active=parent, decision="failed", proposed=None)
    if receipt.get("valid_response"):
        check(receipt["effort"] == "ultra" and not receipt.get("error"), "Invalid receipt")
        answer = json.loads((path / "response.json").read_text(encoding="utf-8"))
        spec = engine.policy(answer["program"])
        if spec in [engine.policy(engine.FOUNDER)] + [x["proposed"] for x in prior]:
            result.update(decision="duplicate", proposed=spec)
        else:
            result, _ = engine.evaluate(rows, prior, spec)
    else:
        check((path / "failed.json").is_file(), "Missing failure record")
    print(topic, len(prior) + 1, result["decision"], receipt.get("total_tokens"), flush=True)
    return result


def series(topic, root, run=False):
    records = json.loads((BASE / (topic + ".json")).read_text(encoding="utf-8"))
    _, rows, original = replay(records)
    fork = original[:1]
    for i in (1, 2):
        folder = root / topic / f"G{i+1}"
        fork.append(advance(topic, rows, fork, folder, run))
    for cohort, data in (("original", rows), ("external", load_external(topic, rows))):
        for i in (1, 2):
            score, _ = engine.compare(data, 2025, fork[i]["active"], original[i]["active"])
            yield dict(topic=topic, cohort=cohort, generation=i+1,
                       no_history_decision=fork[i]["decision"], history_decision=original[i]["decision"],
                       no_history_loss=score["reference_loss"], history_loss=score["candidate_loss"],
                       history_gain=score["gain"], se=score["se"], n=score["n"], journals=score["journals"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", choices=list(engine.TOPICS),
                        help="Make two real model requests into a new directory")
    parser.add_argument("--output", type=Path, default=BASE / "no_trial_history")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.collect:
        list(series(args.collect, args.output, True))
        return
    results = [r for topic in sorted(engine.TOPICS) for r in series(topic, args.output)]
    data = io.StringIO()
    writer = csv.DictWriter(data, list(results[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    path = args.output / "comparison.csv"
    if args.write:
        with path.open("x", encoding="utf8", newline="\n") as stream:
            stream.write(data.getvalue())
    else:
        verify_table(path, results)
    print(data.getvalue())


if __name__ == "__main__":
    main()
