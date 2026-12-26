"""Desktop-only collection and network-free replay for review inheritance."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os

from scripts.evidence_lab import passage_transfer as transfer
from agent.scientist.evidence_lab import review_inheritance as policy

prior = transfer.review.run
old = prior.earlier
runner = old.old.runner
ROOT = prior.ROOT
BASE = ROOT/"docs/rsi/review-inheritance"
read, check, digest, verify = prior.read, prior.check, prior.digest, prior.verify
CHAINS, ROUNDS = range(1, 7), range(1, 6)
PANELS = (("trial-learning", 75), ("generator-inheritance", 75), ("index-transfer", 90))
BLOCK = (5+5+6)*6*78


def inputs():
    code = ("run_review_inheritance", "passage_transfer", "check_passage_policy", "index_calibration",
            "trial_transfer", "run_trial_learning", "run_attribution", "run_feedback")
    files = [Path(__file__).with_name(n+".py") for n in code]
    files += [Path(policy.__file__), Path(policy.__file__).with_name("feedback_attribution.py"),
              Path(runner.desktop.__file__), Path(runner.desktop.__file__).with_name("accounting.py")]
    files += [BASE/"PROTOCOL.md", BASE.parent/"trial-learning"/"decisions.json"]
    files += [BASE.parent/n/"panel.json" for n, _ in PANELS]
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in files}


def design():
    donors = read(BASE.parent/"trial-learning"/"decisions.json")["histories"]
    rules, _, offers = transfer.ix.trial._paths(donors)
    plans = {str(c): {} for c in CHAINS}
    batches = {c: [Counter() for _ in range(15)] for c in CHAINS}
    for name, take in PANELS:
        rows = read(BASE.parent/name/"panel.json")["rows"]
        transfer.ix.trial._validate(rows)
        check(len(rows) >= take, "Insufficient development groups")
        scores = {}
        for row in rows:
            block = Counter()
            for pools in row["reviews"]:
                for fold in transfer.ordered(pools, rules, offers):
                    block.update(fold)
            scores[row["topic"]] = block
        for c in CHAINS:
            sequence = sorted(scores, key=lambda i: old.old.receipts.sha(f"review-v1|{name}|{c}|{i}"))[:take]
            plans[str(c)][name] = sequence
            for j, key in enumerate(sequence):
                batches[c][j % 15].update(scores[key])
    check(all(b.total() == BLOCK for row in batches.values() for b in row), "Unbalanced batches")
    return plans, batches


def response(folder, slot, prompt, complete):
    target = folder/(slot+".json")
    if target.exists():
        row = read(target)
    else:
        check(complete is not None, "Missing response "+slot)
        row = runner.invoke(target, slot, prompt, complete)
    sha = old.old.receipts.sha
    check(row["id"] == slot and row["prompt"] == prompt and row["prompt_sha256"] == sha(prompt),
          "Prompt mismatch")
    check(row["requested"] == "gpt-6.3-astra" and row["effort"] == "ultra", "Unexpected profile")
    if isinstance(row.get("raw"), str):
        check(row["answer_sha256"] == sha(row["raw"]), "Answer mismatch")
        check(len(row["raw"]) <= 8000 or row.get("error") == "oversize_response", "Oversize response")
    for k in ("input_tokens", "output_tokens", "total_tokens", "reasoning_output_tokens", "cached_input_tokens"):
        check(row.get(k) is None or type(row[k]) is int and row[k] >= 0, "Invalid usage")
    i, o = row["input_tokens"], row["output_tokens"]
    check(row["total_tokens"] == (None if None in (i, o) else i+o), "Total token mismatch")
    for k, count in (("cached_input_tokens", i), ("reasoning_output_tokens", o)):
        check(row.get(k) is None or count is None or row[k] <= count, "Invalid token subset")
    if row.get("error"):
        return None, row["error"], row
    check(row.get("exit") == 0 and isinstance(row.get("raw"), str), "Unreported error")
    try:
        program = policy.parse(row["raw"])
    except (ValueError, TypeError, RecursionError):
        return None, "invalid_program", row
    return program, None, row


def requests(g, paths, batches):
    """Sample once per identical prompt. Round and path IDs are part of the input."""
    unique, links = {}, {}
    for c in CHAINS:
        shift = (c+g) % 4
        for arm in policy.ARMS[shift:]+policy.ARMS[:shift]:
            label = f"{c}-{arm}"
            prompt = policy.question(c, g, arm, paths[label], batches[c][:3*(g-1)])
            if prompt not in unique:
                unique[prompt] = f"g{g}-c{c}-{arm}"
            links[label] = unique[prompt]
    return {slot: prompt for prompt, slot in unique.items()}, links


def collect(*, complete=None, workers=1):
    directory = BASE/"calls"
    stamp = BASE/"locked.json"
    if stamp.exists():
        complete = None
    live = complete is not None
    if live:
        check(not (BASE/"test.json").exists() and not (BASE/"results.json").exists(), "Exposed")
        directory.mkdir(exist_ok=True)
        check((BASE/"dispatch.json").exists() or not list(directory.iterdir()), "Missing dispatch")
    check(directory.is_dir() and not directory.is_symlink(), "Receipt directory")
    if stamp.exists():
        verify(stamp, old.old.receipts.fingerprint(BASE), create=False)
    plans, batches = design()
    cfg = dict(requested="gpt-6.3-astra", effort="ultra", timeout=360, answer_limit=8000,
               arms=list(policy.ARMS), sha=inputs(), groups=plans)
    verify(BASE/"dispatch.json", cfg, create=live)
    files = list(directory.iterdir())
    check(all(p.is_file() and not p.is_symlink() and p.suffix == ".json" for p in files),
          "Pending or unsafe receipt")
    seen = {p.stem for p in files}
    paths = {f"{c}-{a}": [] for c in CHAINS for a in policy.ARMS}
    usage = {}
    for g in ROUNDS:
        prompts, links = requests(g, paths, batches)
        current = {name for name in seen if name.startswith(f"g{g}-")}
        check(current <= prompts.keys(), "Unexpected slot")
        if seen - current:
            check(current == prompts.keys(), "Earlier round is incomplete")
        seen -= current
        outcomes = {}
        for slot, prompt in prompts.items():
            if slot in current:
                outcomes[slot] = response(directory, slot, prompt, None)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = {s: pool.submit(response, directory, s, p, complete)
                    for s, p in prompts.items() if s not in current}
            for slot, job in jobs.items():
                outcomes[slot] = job.result()
        for slot, (program, error, row) in outcomes.items():
            usage[slot] = {k: row.get(k) for k in ("input_tokens", "output_tokens", "total_tokens",
                "cached_input_tokens", "reasoning_output_tokens", "actual_model", "version", "cost_usd",
                "reconnections", "https_retry", "seconds")}
            usage[slot]["error"] = error
        for label, slot in links.items():
            c = int(label.split("-")[0])
            arm = label.split("-")[1]
            start = 3*(g-1)
            program, error, row = outcomes[slot]
            event = policy.advance(paths[label], arm, program, error, batches[c][:start],
                                   batches[c][start:start+3])
            paths[label].append(dict(event, slot=slot))
        print("G", g, "physical", len(prompts), "failed", sum(bool(x[1]) for x in outcomes.values()),
              "actions", dict(Counter(path[-1]["action"] for path in paths.values())), flush=True)
        if live and all(x[1] for x in outcomes.values()):
            raise RuntimeError("All requests failed. Preserve the round.")
    check(not seen and {p.name for p in directory.iterdir()} == {k+".json" for k in usage}, "Extra slots")
    ledger = dict(usage=usage, histories=paths)
    verify(BASE/"decisions.json", ledger, create=live)
    verify(stamp, old.old.receipts.fingerprint(BASE), create=live)
    print(len(usage), "physical requests", sum(x["total_tokens"] or 0 for x in usage.values()), "known tokens")
    return ledger


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 13), default=1)
    args = parser.parse_args()
    if args.collect:
        check(all(os.getenv(k, "local").strip().lower() == "local"
                  for k in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE"))
              and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Desktop only")
    collect(complete=runner.desktop.request if args.collect else None, workers=args.workers)
