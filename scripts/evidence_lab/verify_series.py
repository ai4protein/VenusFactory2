"""Verify chronological evidence notebooks without a network, credentials or a model call."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import crosscheck

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from agent.scientist.evidence_lab import engine, notebook  # noqa: E402

BASE = ROOT / "docs/rsi/evidence-lab"
STEPS = ["agent", "scientist", "scientist", "scientist", "researcher"]


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def import_bundle(filename):
    """Consume one explicit lineage. Never select from multiple results by score."""
    with ZipFile(filename) as z:
        manifest = json.loads(z.read("manifest.json"))
        check(all(digest(z.read(k)) == v for k, v in manifest.items()), "Manifest mismatch")
        prefix = ""
        history = []
        while len(history) < len(STEPS):
            run = json.loads(z.read(prefix + "run.json"))
            usage = json.loads(z.read(prefix + "usage.json"))
            response = json.loads(z.read(prefix + "response.json"))
            check(run["answer"] == response and run["status"] == "complete", "Unexpected stage")
            check(run["route"] == "desktop" and usage["requested"] == notebook.MODEL and
                  usage["effort"] == "ultra" and usage["valid_response"], "Invalid model receipt")
            check(digest(z.read(prefix + "request.txt")[:-1]) == usage["prompt_sha256"], "Prompt mismatch")
            history.append(dict(id=run["id"], step=run["step"], topic=run["topic"], parent_id=run["parent_id"],
                                snapshot=run["snapshot"], response=response, usage=usage))
            if not run["parent_id"]:
                break
            prefix = "history/" + run["parent_id"] + "/"
        return list(reversed(history))


def load_external(topic, rows):
    folder = BASE / "external"
    raw = (folder / "records.csv").read_bytes()
    check(digest(raw) == json.loads((folder / "provenance.json").read_text())["sha256"], "External digest")
    samples = [engine.Article(r["id"], int(r["year"]), r["field"], r["journal"], int(r["words"]),
                              int(r["question"]), int(r["colon"]), int(r[engine.TOPICS[topic]]))
               for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))]
    check(len(set(r.id for r in rows + samples)) == len(rows) + len(samples), "Duplicate across waves")
    check({r.year for r in samples} == {2022, 2023, 2024, 2025}, "Incorrect external years")
    return samples


def verify_prompt(prompt, receipt):
    """Check the exact archived bytes, then compare recalculated aggregate statistics."""
    sha = receipt["prompt_sha256"]
    if digest(prompt.encode()) == sha:
        return
    archive = json.loads((BASE / "prompts.json").read_bytes())
    original = archive.get(sha, "")
    check(original and digest(original.encode()) == sha, "Prompt digest mismatch")
    header, body = original.split("\nEvidence:\n", 1)
    new_header, new_body = prompt.split("\nEvidence:\n", 1)
    check(header == new_header, "Changed instructions")
    expected, actual = json.loads(body), json.loads(new_body)
    # Only the recalculated loss fields may be affected by floating-point rounding.
    for old, new in zip(expected["prior_trials"], actual["prior_trials"], strict=True):
        for key in ("gate", "audit"):
            check(crosscheck.compare(old.pop(key), new.pop(key), key) < 1e-15, "Replayed gain differs")
    for old, new in zip(expected["context"].pop("final_scores", []),
                        actual["context"].pop("final_scores", []), strict=True):
        check(crosscheck.compare(old, new, "holdout") < 1e-15, "Replayed holdout differs")
    check(expected == actual, "Unexpected model input")


def verify_table(path, rows):
    with path.open(encoding="utf-8", newline="") as f:
        saved = list(csv.DictReader(f))
    for row, old in zip(rows, saved, strict=True):
        check(row.keys() == old.keys(), "Changed columns")
        for k, value in row.items():
            if type(value) is float:
                check(abs(value - float(old[k])) < 1e-15, f"Recomputed {path.name} differs at {k}")
            else:
                check(str(value) == old[k], "Changed table labels or counts")


def replay(records):
    check([r["step"] for r in records] == STEPS, "Incomplete lineage")
    topic = records[0]["topic"]
    rows, meta = engine.load(topic)
    prior, parent = [], {}
    for r in records:
        check(r["parent_id"] == parent.get("id") and r["topic"] == topic, "Broken parent link")
        check(r["snapshot"] == meta["sha256"], "Unexpected development data")
        prompt, _, _, _ = notebook._prepare(rows, r, parent)
        verify_prompt(prompt, r["usage"])
        receipt = r["usage"]
        check(receipt.get("requested") == notebook.MODEL and receipt.get("effort") == "ultra"
              and receipt.get("stage") == r["step"] and receipt.get("route") == "desktop"
              and receipt.get("valid_response") and not receipt.get("error"), "Invalid receipt")
        check(receipt["total_tokens"] == receipt["input_tokens"] + receipt["output_tokens"],
              "Unexpected total tokens")
        answer = r["response"]
        if r["step"] == "scientist":
            check(answer["program"] not in [engine.policy(engine.FOUNDER)] + [p["proposed"] for p in prior],
                  "Repeated policy")
            proposal, _ = engine.evaluate(rows, prior, answer["program"])
            prior.append(dict(proposal, hypothesis=answer["hypothesis"], falsifier=answer["falsifier"]))
        parent = dict(r, answer=answer, history=prior)
    return topic, rows, prior


def contrasts(topic, cohort, rows, history):
    """Each additional comparison is diagnostic and does not change the inherited state."""
    test = [r for r in rows if r.year == 2025]
    fields = sorted({r.field for r in test})
    founder = engine.FOUNDER
    checkpoints = [founder] + [p["active"] for p in history]
    for i, spec in enumerate(checkpoints):
        _, trace = engine.compare(rows, 2025, founder, spec)
        _, adjacent = engine.compare(rows, 2025, checkpoints[max(0, i-1)], spec)
        for field in ["all"] + fields:
            ids = [j for j, r in enumerate(test) if r.field == field or field == "all"]
            view = [test[j] for j in ids]
            def losses(sample, key):
                return [(sample[j]["label"] - sample[j][key]) ** 2 for j in ids]
            chosen = losses(trace, "candidate")
            def stat(sample):
                ref = losses(sample, "reference")
                return engine.estimate(view, [x-y for x, y in zip(ref, chosen, strict=True)])
            change, delta = stat(trace), stat(adjacent)
            yield dict(topic=topic, cohort=cohort, field=field, checkpoint=i,
                       n=change["n"], journals=change["journals"], brier=sum(chosen)/len(chosen),
                       gain=change["gain"], se=change["se"], adjacent=delta["gain"], adjacent_se=delta["se"])


def check_series(external):
    results, discarded = [], []
    for item in sorted(engine.TOPICS):
        records = json.loads((BASE / (item + ".json")).read_text(encoding="utf-8"))
        topic, rows, history = replay(records)
        check(item == topic, "Unexpected filename")
        print(topic, "calls", len(records), "reported tokens", sum(r["usage"]["total_tokens"] for r in records))
        print("decisions", [r["decision"] for r in history])
        cohorts = {"original": rows}
        if external:
            cohorts["external"] = load_external(topic, rows)
        for cohort, data in cohorts.items():
            contrasts_here = list(contrasts(topic, cohort, data, history))
            pooled = [r for r in contrasts_here if r["field"] == "all"]
            print(cohort, "gain", [round(r["gain"], 7) for r in pooled], "G3 SE", round(pooled[-1]["se"], 7))
            results.extend(contrasts_here)
            for h in history:
                if h["decision"] != "accept":
                    change, _ = engine.compare(data, 2025, h["parent"], h["proposed"])
                    discarded.append(dict(topic=topic, cohort=cohort, G=h["generation"], decision=h["decision"],
                                          gain_if_accepted=change["gain"], se=change["se"]))
    return results, discarded


def check_ssh_repeat():
    """This is a repeat on the same articles, separate from the original series."""
    records = json.loads((BASE / "ssh_repeat.json").read_bytes())
    check(all(r["usage"].get("transport") == "ssh-stdio" for r in records), "Unexpected transport")
    topic, rows, history = replay(records)
    check(topic == "review_indexing", "Unexpected repeat endpoint")
    print("SSH repeat", sum(r["usage"]["total_tokens"] for r in records), "reported tokens")
    for cohort, data in (("original", rows), ("external", load_external(topic, rows))):
        changes = [r["gain"] for r in contrasts(topic, cohort, data, history) if r["field"] == "all"]
        print(cohort, "repeat", [round(x, 7) for x in changes])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--import-zip", type=Path, action="append", default=[])
    p.add_argument("--original-only", action="store_true")
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    for file in args.import_zip:
        records = import_bundle(file)
        topic, _, _ = replay(records)
        with (BASE / (topic + ".json")).open("x", encoding="utf-8", newline="\n") as out:
            json.dump(records, out, ensure_ascii=False, indent=2, sort_keys=True)
            out.write("\n")
    stats, discarded = check_series(not args.original_only)
    if not args.original_only:
        check_ssh_repeat()
        for filename, rows in [("holdout.csv", stats), ("discarded.csv", discarded)]:
            output = io.StringIO()
            writer = csv.DictWriter(output, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
            path = BASE / filename
            if args.write:
                with path.open("x", encoding="utf8", newline="\n") as stream:
                    stream.write(output.getvalue())
            else:
                verify_table(path, rows)


if __name__ == "__main__":
    main()
