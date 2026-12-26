"""Offline rule evolution using only frozen historical literature scores."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path

from scripts.evidence_lab import run_memory as old
from agent.scientist.evidence_lab import trial_learning as policy

ROOT = old.runner.ROOT
BASE = ROOT/"docs/rsi/trial-learning"
CHAINS = range(1, 7)
STEPS = range(1, 6)
read, check, verify, digest = old.read, old.check, old.verify, old.inputs
CURRENT = ("record", "shuffled", "state", "empirical")


def order(g):
    arms = policy.ARMS
    for c in CHAINS:
        j = (c+g) % 3
        for name in (("shared",) if g == 1 else arms[j:]+arms[:j]):
            yield c, name, f"g{g}-c{c}-{name}"


def design(base):
    """A trial has three fresh blocks. No role crosses block boundaries."""
    memory = base.parent/"decision-memory"
    rank = read(memory/"dispatch.json")["design"]
    check(rank["anchor"] == [0, 1, 0, 0, 0], "Changed reference")
    catalog = {}
    for source, file, n, take in (("historical", "development.json", 510, 165),
                                   ("expert", "transfer.json", 151, 45)):
        scores = old.panel.Panel(read(memory/file)["rows"], source=source)
        eligible = set(scores.families)
        if source == "historical":
            eligible -= set(rank["calibration"])
        check(len(eligible) == n, "Unexpected family count")
        groups = {}
        for c in CHAINS:
            items, _ = old.panel.chunks(eligible, f"staged-{source}-{c}")
            groups[c] = items[:take]
        catalog[source] = scores, groups

    plans = {str(c): {s: entries[c] for s, (_, entries) in catalog.items()} for c in CHAINS}
    materials = {}
    for c in CHAINS:
        observed = [[] for _ in range(15)]
        for data, groups in catalog.values():
            for i, trio in enumerate(groups[c]):
                observed[i % 15].extend(data.common(trio, rank["anchor"], rank["menu"]))
        panels = [Counter(t for cases in block for t in cases) for block in observed]
        check(all(sum(block.values()) == 1260 for block in panels), "Unequal opportunity")
        materials[c] = observed, panels
    return plans, materials


def manifest(base, plans):
    files = [base/"PROTOCOL.md", Path(__file__), Path(policy.__file__), Path(policy.rules.__file__),
             Path(policy.rules.__file__).with_name("screening.py"), Path(old.runner.desktop.__file__),
             Path(old.runner.desktop.__file__).with_name("accounting.py")]
    files += [base.parent/"decision-memory"/k for k in ("dispatch.json", "development.json", "transfer.json")]
    files += [Path(__file__).with_name(m+".py") for m in (
        "run_feedback", "run_attribution", "run_memory", "memory_panel", "score_trial_learning",
        "fetch_trial_titles")]
    return dict(sha={p.relative_to(ROOT).as_posix(): digest(p) for p in files},
                slots=[n for g in STEPS for _, _, n in order(g)],
                requested="gpt-6.3-astra", effort="ultra", timeout=360, max_chars=8000, plans=plans)


def interpret(row, name, text):
    sha = old.receipts.sha
    check(row["id"] == name and row["prompt"] == text and row["prompt_sha256"] == sha(text),
          "Prompt mismatch "+name)
    check(row["requested"] == "gpt-6.3-astra" and row["effort"] == "ultra", "Bad model profile")
    if isinstance(row.get("raw"), str):
        check(row["answer_sha256"] == sha(row["raw"]), "Answer mismatch")
        check(len(row["raw"]) <= 8000 or row.get("error") == "oversize_response", "Excess length")
    for k in ("input_tokens", "output_tokens", "total_tokens", "reasoning_output_tokens", "cached_input_tokens"):
        check(row.get(k) is None or type(row[k]) is int and row[k] >= 0, "Invalid usage")
    i, o = row["input_tokens"], row["output_tokens"]
    check(row["total_tokens"] == (i+o if None not in (i, o) else None), "Inconsistent usage")
    for key, count in (("cached_input_tokens", i), ("reasoning_output_tokens", o)):
        check(row.get(key) is None or count is None or row[key] <= count, "Usage subset")
    if row.get("error"):
        return None, row["error"]
    check(row.get("exit") == 0, "Failed receipt without error")
    try:
        return policy.parse(row.get("raw")), None
    except (TypeError, ValueError, RecursionError):
        return None, "invalid_generator"


def response(folder, name, text, complete):
    file = folder/(name+".json")
    if file.is_file():
        row = read(file)
    else:
        check(complete is not None, "Missing slot "+name)
        row = old.runner.invoke(file, name, text, complete)
    return row, *interpret(row, name, text)


def check_files(folder, allowed):
    check(folder.is_dir() and not folder.is_symlink(), "Bad receipt directory")
    entries = set()
    for f in folder.iterdir():
        check(f.is_file() and not f.is_symlink() and f.name in allowed,
              "Pending, unknown or unsafe receipt")
        entries.add(f.name)
    missing = False
    for g in STEPS:
        expected = {name+".json" for c, arm, name in order(g)}
        check(not missing or not entries & expected, "Future receipt after incomplete round")
        missing |= bool(expected-entries)


def collect(base=BASE, *, complete=None, workers=1):
    folder, lock = base/"calls", base/"locked.json"
    spec, materials = design(base)
    cfg = manifest(base, spec)
    if lock.exists():
        complete = None
        verify(lock, old.receipts.fingerprint(base), create=False)
    if complete:
        check(not any((base/n).exists() for n in ("panel.json", "results.json")), "Exposure before requests")
        folder.mkdir(exist_ok=True)
        check((base/"dispatch.json").exists() or not list(folder.iterdir()), "Missing dispatch")
    verify(base/"dispatch.json", cfg, create=bool(complete))
    allowed = {s+".json" for s in cfg["slots"]}
    check_files(folder, allowed)
    paths = {(c, arm): [] for c in CHAINS for arm in CURRENT}
    usage = {}

    def current(path):
        return path[-1]["after"] if path else policy.START

    def advance(c, arm, program, error, offset, slot):
        path = paths[c, arm]
        panels = materials[c][1]
        transition = policy.evolve(current(path), program, error, panels[:offset],
                                   panels[offset:offset+3], control=arm == "empirical")
        path.append(dict(transition, slot=slot))
        return transition

    for g in STEPS:
        work = []
        offset = 3*(g-1)
        for c, arm, name in order(g):
            path = [] if g == 1 else paths[c, arm]
            facts = {} if g == 1 else policy.memory(arm, c, path, materials[c][0][:offset])
            text = policy.prompt(c, g, current(path), facts)
            args = folder, name, text, complete
            frozen = response(*args) if (folder/(name+".json")).exists() else None
            work.append((c, arm, name, args, frozen))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            todo = [(c, a, name, frozen, None if frozen else pool.submit(response, *args))
                    for c, a, name, args, frozen in work]
            for c, arm, name, frozen, task in todo:
                row, program, error = frozen or task.result()
                usage[name] = {k: row.get(k) for k in ("input_tokens", "output_tokens", "total_tokens",
                    "cached_input_tokens", "reasoning_output_tokens", "actual_model", "version", "cost_usd",
                    "reconnections", "https_retry", "seconds")}
                usage[name]["error"] = error
                for a in policy.ARMS if g == 1 else (arm,):
                    transition = advance(c, a, program, error, offset, name)
                if complete:
                    print(name, error or transition["action"], row["total_tokens"], flush=True)
        for c in CHAINS:
            advance(c, "empirical", None, None, offset, None)
        if complete and all(paths[c, a][-1]["error"] for c in CHAINS for a in policy.ARMS):
            raise RuntimeError("No valid response. Keep every failed slot.")
    check(set(usage) == set(cfg["slots"]), "Incomplete schedule")
    check_files(folder, allowed)
    ledger = dict(usage=usage, histories={f"{c}-{arm}": v for (c, arm), v in paths.items()})
    verify(base/"decisions.json", ledger, create=bool(complete))
    verify(lock, old.receipts.fingerprint(base), create=bool(complete))
    print(len(usage), "attempts", sum(v["total_tokens"] or 0 for v in usage.values()), "reported tokens")
    return ledger


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect", action="store_true")
    cli.add_argument("--workers", type=int, default=1, choices=range(1, 13))
    opts = cli.parse_args()
    if opts.collect:
        check(all(os.getenv(k, "local").strip().lower() == "local"
                  for k in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE"))
              and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Desktop only")
    collect(complete=old.runner.desktop.request if opts.collect else None, workers=opts.workers)


if __name__ == "__main__":
    main()
