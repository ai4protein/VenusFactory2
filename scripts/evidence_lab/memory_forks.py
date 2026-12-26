"""Two independent continuations of each recorded parent. Never edit the source paths."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os

from . import run_memory as run
from . import score_forks

dm, check, read, verify = run.dm, run.check, run.read, run.verify
BRANCHES = ("record", "replay")


def order():
    """Balance first position for both prompts within each path and generation."""
    for g in range(2, 6):
        for c in run.CHAINS:
            for arm in (BRANCHES if (c+g) % 2 == 0 else BRANCHES[::-1]):
                yield c, g, arm, f"fork-g{g}-c{c}-{arm}"


def manifest(base):
    files = [base/name for name in ("locked.json", "dispatch.json", "decisions.json", "forks.md")]
    files.extend([Path(__file__), Path(score_forks.__file__)])
    return dict(sha={f.name: run.inputs(f) for f in files},
                slots=[n for c, g, arm, n in order()], requested="gpt-6.3-astra",
                effort="ultra", timeout=360, max_chars=8000)


def fork_inputs(parent_paths, design, data):
    fixed = {c: run.panel.prepare(data, design, c) for c in run.CHAINS}
    schedule = []
    for c, g, arm, name in order():
        path = parent_paths[c, "record"][:g-1]
        state = path[-1]["after"]
        start = 3*(g-1)
        blocks, names = fixed[c]
        facts = dm.memory(c, arm, path, blocks[:start], design["menu"])
        prompt = dm.prompt(c, g, state, design["anchor"], design["menu"], facts)
        schedule.append((c, g, arm, name, state, prompt, blocks[start:start+3], names[start:start+3]))
    return schedule


def paired(schedule, design, data, folder, complete, workers):
    usage, answers, pending = {}, {}, []
    for entry in schedule:
        name, text = entry[3], entry[5]
        args = folder, name, text, complete
        result = run.response(*args) if (folder/(name+".json")).exists() else None
        pending.append((entry, result, args))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        tasks = [(entry, answer, None if answer else pool.submit(run.response, *args))
                 for entry, answer, args in pending]
        for entry, answer, task in tasks:
            c, g, arm, name, state, text, blocks, names = entry
            row, proposed, error = answer or task.result()
            usage[name] = {k: row.get(k) for k in (
                "version", "seconds", "total_tokens", "input_tokens", "output_tokens", "cached_input_tokens",
                "reasoning_output_tokens", "reconnections", "https_retry")}
            usage[name]["error"] = error

            def values(weights):
                return [data.average(keys, weights) for keys in names]

            transition = dm.update(state, proposed, error, design["anchor"], blocks, values)
            answers[c, g, arm] = text, dict(transition, slot=name)
            if complete:
                print(name, error or transition["upgrade"]["action"], row.get("total_tokens"), flush=True)
    forks = []
    for g in range(2, 6):
        for c in run.CHAINS:
            a, b = answers[c, g, "record"], answers[c, g, "replay"]
            check(a[1]["before"] == b[1]["before"], "Unpaired parents")
            forks.append(dict(chain=c, generation=g, identical=a[0] == b[0], record=a[1], replay=b[1]))
    return dict(usage=usage, forks=forks)


def collect(base=run.BASE, *, complete=None, workers=1):
    check((base/"locked.json").exists(), "Seal original paths first")
    paths, design = run.collect(base)
    data = run.panel.Panel(read(base/"development.json")["rows"], source="historical")
    schedule = fork_inputs(paths, design, data)
    study = base/"forks"
    cfg = manifest(base)
    folder, lock = study/"calls", study/"locked.json"
    if lock.exists():
        complete = None
        verify(lock, run.receipts.fingerprint(study), create=False)
    if complete:
        check(not (base/"transfer.json").exists(), "Scored before forks")
        folder.mkdir(exist_ok=True, parents=True)
        check((study/"dispatch.json").exists() or not list(folder.iterdir()), "Missing plan")
    verify(study/"dispatch.json", cfg, create=bool(complete))
    allowed = {n+".json" for n in cfg["slots"]}
    check(not folder.is_symlink() and all(f.name in allowed and f.is_file() and not f.is_symlink()
                                         for f in folder.iterdir()), "Unresolved or extra fork")
    results = paired(schedule, design, data, folder, complete, workers)
    check(set(results["usage"]) == set(cfg["slots"]), "Missing branch")
    verify(study/"decisions.json", results, create=bool(complete))
    verify(lock, run.receipts.fingerprint(study), create=bool(complete))
    print(len(results["usage"]), "attempts", sum(r["total_tokens"] or 0 for r in results["usage"].values()),
          "known tokens")
    return design, results["forks"]


def evaluate(base=run.BASE, *, write=False):
    design, cases = collect(base)
    check(read(base/"results.json")["transfer"] == run.inputs(base/"transfer.json"), "Different panel")
    output = score_forks.score_forks(read(base/"transfer.json")["rows"], design, cases)
    verify(base/"forks/results.json", output, create=write)
    print("Verified same-parent continuations")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--collect", action="store_true")
    group.add_argument("--write", action="store_true")
    p.add_argument("--workers", type=int, choices=range(1, 13), default=1)
    opts = p.parse_args()
    if opts.collect:
        check(all(os.getenv(k, "local").strip().lower() == "local"
                  for k in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE"))
              and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Desktop only")
        collect(complete=run.runner.desktop.request, workers=opts.workers)
    else:
        evaluate(write=opts.write)
