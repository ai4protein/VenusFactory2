"""Five rounds of inherited generators. Development uses historical numeric panels only."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import os
from pathlib import Path

from scripts.evidence_lab import run_trial_learning as earlier
from agent.scientist.evidence_lab import generator_inheritance as policy

ROOT = earlier.ROOT
BASE = ROOT/"docs/rsi/generator-inheritance"
CHAINS, STEPS = earlier.CHAINS, earlier.STEPS
check, verify, read, digest = earlier.check, earlier.verify, earlier.read, earlier.digest
HISTORY = (*policy.ARMS, "empirical")


def order(g):
    for c in CHAINS:
        offset = (2*c+g) % 3
        for arm in (("shared",) if g == 1 else policy.ARMS[offset:]+policy.ARMS[:offset]):
            yield c, arm, f"g{g}-c{c}-{arm}"


def design(base):
    memory = base.parent/"decision-memory"
    rank = read(memory/"dispatch.json")["design"]
    check(rank["anchor"] == [0, 1, 0, 0, 0], "Changed reference")
    plans = {str(c): {} for c in CHAINS}
    panels = {c: [Counter() for _ in range(15)] for c in CHAINS}
    for source, file, n, take in (("historical", "development.json", 510, 165),
                                   ("expert", "transfer.json", 151, 45)):
        scores = earlier.old.panel.Panel(read(memory/file)["rows"], source=source)
        eligible = set(scores.families)
        if source == "historical":
            eligible -= set(rank["calibration"])
        check(len(eligible) == n, "Unexpected family count")
        for c in CHAINS:
            groups, _ = earlier.old.panel.chunks(eligible, f"inherit-{source}-{c}")
            plans[str(c)][source] = groups[:take]
            for i, group in enumerate(groups[:take]):
                for cases in scores.common(group, rank["anchor"], rank["menu"]):
                    panels[c][i % 15].update(cases)
    check(all(block.total() == 1260 for row in panels.values() for block in row), "Unbalanced design")
    return plans, panels


def manifest(base, plans):
    files = [base/"PROTOCOL.md", Path(__file__), Path(policy.__file__), Path(earlier.__file__),
             Path(policy.trial.__file__), Path(policy.trial.rules.__file__),
             Path(policy.__file__).with_name("decision_memory.py"),
             Path(policy.__file__).with_name("screening.py"),
             Path(earlier.old.runner.desktop.__file__),
             Path(earlier.old.runner.desktop.__file__).with_name("accounting.py")]
    files += [base.parent/"decision-memory"/k for k in ("dispatch.json", "development.json", "transfer.json")]
    files += [Path(__file__).with_name(m+".py") for m in (
        "run_feedback", "run_attribution", "run_memory", "memory_panel", "fetch_replication_titles",
        "score_inheritance", "inheritance_transfer")]
    return dict(sha={p.relative_to(ROOT).as_posix(): digest(p) for p in files},
                slots=[n for g in STEPS for _, _, n in order(g)],
                requested="gpt-6.3-astra", effort="ultra", timeout=360, max_chars=8000, plans=plans)


def guard(folder, cfg):
    check(folder.is_dir() and not folder.is_symlink(), "Unsafe directory")
    found = set()
    allowed = set(cfg["slots"])
    for f in folder.iterdir():
        check(f.is_file() and not f.is_symlink() and f.suffix == ".json" and f.stem in allowed,
              "Unresolved or unexpected receipt")
        found.add(f.stem)
    gap = False
    for g in STEPS:
        slots = {slot for _, _, slot in order(g)}
        check(not gap or not found & slots, "Premature receipt")
        gap |= not slots <= found


def collect(base=BASE, *, complete=None, workers=1):
    folder, lock = base/"calls", base/"locked.json"
    plans, data = design(base)
    cfg = manifest(base, plans)
    if lock.exists():
        complete = None
        verify(lock, earlier.old.receipts.fingerprint(base), create=False)
    if complete:
        check(not any((base/k).exists() for k in ("panel.json", "results.json")), "Exposure before collection")
        folder.mkdir(exist_ok=True)
        check((base/"dispatch.json").exists() or not list(folder.iterdir()), "Missing dispatch")
    verify(base/"dispatch.json", cfg, create=bool(complete))
    guard(folder, cfg)
    paths = {f"{c}-{arm}": [] for c in CHAINS for arm in HISTORY}
    usage = {}

    def advance(c, arm, generator, error, slot):
        path = paths[f"{c}-{arm}"]
        start = 3*len(path)
        transition = policy.advance(path, generator, error, data[c][:start],
                                    data[c][start:start+3], empirical=arm == "empirical")
        path.append(dict(transition, slot=slot))
        return transition

    for g in STEPS:
        jobs = []
        for c, arm, name in order(g):
            source = "active" if g == 1 else arm
            text = policy.question(c, g, source, paths[f"{c}-{source}"], data[c][:3*(g-1)])
            args = folder, name, text, complete
            frozen = earlier.response(*args) if (folder/(name+".json")).exists() else None
            jobs.append((c, arm, name, args, frozen))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            pending = [(c, a, n, r, None if r else pool.submit(earlier.response, *args))
                       for c, a, n, args, r in jobs]
            for c, arm, name, found, job in pending:
                row, generator, error = found or job.result()
                usage[name] = {k: row.get(k) for k in ("input_tokens", "output_tokens", "total_tokens",
                    "cached_input_tokens", "reasoning_output_tokens", "actual_model", "version", "cost_usd",
                    "reconnections", "https_retry", "seconds")}
                usage[name]["error"] = error
                for a in policy.ARMS if g == 1 else (arm,):
                    outcome = advance(c, a, generator, error, name)
                if complete:
                    print(name, error or outcome["action"], row["total_tokens"], flush=True)
        for c in CHAINS:
            advance(c, "empirical", None, None, None)
        if complete and all(paths[f"{c}-{a}"][-1]["error"] for c in CHAINS for a in policy.ARMS):
            raise RuntimeError("Entire round failed, retain receipts")
    guard(folder, cfg)
    check(set(usage) == set(cfg["slots"]), "Missing attempts")
    ledger = dict(usage=usage, histories=paths)
    verify(base/"decisions.json", ledger, create=bool(complete))
    verify(lock, earlier.old.receipts.fingerprint(base), create=bool(complete))
    print(len(usage), "attempts", sum(x["total_tokens"] or 0 for x in usage.values()), "known tokens")
    return ledger


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 13), default=1)
    opts = parser.parse_args()
    if opts.collect:
        check(all(os.getenv(k, "local").strip().lower() == "local"
                  for k in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE"))
              and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Desktop only")
    collect(complete=earlier.old.runner.desktop.request if opts.collect else None, workers=opts.workers)
