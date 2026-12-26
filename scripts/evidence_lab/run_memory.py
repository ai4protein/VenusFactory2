"""Five matched calendar rounds. Collection cannot read the external outcomes."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os

from . import memory_panel as panel, run_attribution as receipts
from .memory_panel import dm, runner

BASE = runner.ROOT/"docs/rsi/decision-memory"
CHAINS = range(1, 7)
GENERATIONS = range(1, 6)
check, save = runner.check, runner.save
read, inputs, verify = receipts.read, receipts.inputs, receipts.require_same


def jobs(g):
    for c in CHAINS:
        offset = (c+g) % len(dm.ARMS)
        arms = ("shared",) if g == 1 else dm.ARMS[offset:] + dm.ARMS[:offset]
        for a in arms:
            yield c, a, f"g{g}-c{c}-{a}"


def manifest(design, base):
    directory = Path(__file__).parent
    files = [base/x for x in ("PROTOCOL.md", "exclusions.json", "development.json", "inventory.json")]
    files += [directory/(name+".py") for name in (
        "run_memory", "memory_panel", "memory_development", "fetch_relish", "attribution_corpus",
        "relish_corpus", "relish_exclusions", "score_memory", "evaluate_memory",
        "run_attribution", "run_feedback")]
    files += [Path(m.__file__) for m in (dm, dm.gate, runner.desktop)]
    files += [Path(dm.__file__).with_name("screening.py"),
              Path(runner.desktop.__file__).with_name("accounting.py")]
    return dict(sha={p.relative_to(runner.ROOT).as_posix(): inputs(p) for p in files}, design=design,
                slots=[n for g in GENERATIONS for _, _, n in jobs(g)],
                requested="gpt-6.3-astra", effort="ultra", timeout=360, max_chars=8000)


def response(folder, name, question, complete):
    path = folder/(name+".json")
    row = read(path) if path.exists() or not complete else runner.invoke(path, name, question, complete)
    check(row["prompt_sha256"] == receipts.sha(question) and row["prompt"] == question
          and row["id"] == name and row["requested"] == "gpt-6.3-astra" and row["effort"] == "ultra",
          "Prompt mismatch "+name)
    if isinstance(row.get("raw"), str):
        check(row["answer_sha256"] == receipts.sha(row["raw"]), "Response mismatch")
        check(len(row["raw"]) <= 8000 or row.get("error") == "oversize_response", "Unbounded response")
    for part in ("input_tokens", "output_tokens", "cached_input_tokens", "reasoning_output_tokens", "total_tokens"):
        check(row.get(part) is None or type(row[part]) is int and row[part] >= 0, "Invalid usage")
    i, o = row["input_tokens"], row["output_tokens"]
    check(row["total_tokens"] == (None if None in (i, o) else i+o), "Token mismatch")
    for key, total in (("cached_input_tokens", i), ("reasoning_output_tokens", o)):
        check(row.get(key) is None or total is None or row[key] <= total, "Invalid token subset")
    if row.get("error"):
        return row, None, row["error"]
    try:
        return row, dm.parse(row.get("raw")), None
    except (TypeError, ValueError, RecursionError):
        return row, None, "invalid_program"


def collect(base=BASE, *, complete=None, workers=1):
    rows = read(base/"development.json")["rows"]
    data = panel.Panel(rows, source="historical")
    design = panel.train_design(data, CHAINS)
    spec = manifest(design, base)
    folder, lock, dispatch = base/"calls", base/"locked.json", base/"dispatch.json"
    if lock.exists():
        complete = None
        verify(lock, receipts.fingerprint(base), create=False)
    if complete:
        check(not (base/"transfer.json").exists(), "Exposure before seal")
        folder.mkdir(exist_ok=True)
        check(dispatch.exists() or not list(folder.iterdir()), "Missing dispatch")
    verify(dispatch, spec, create=bool(complete))
    allowed = {n+".json" for n in spec["slots"]}
    check(not folder.is_symlink() and all(x.name in allowed and x.is_file() and not x.is_symlink()
                                         for x in folder.iterdir()), "Pending or extra slot")
    anchor, menu = design["anchor"], design["menu"]
    fixed = {c: panel.prepare(data, design, c) for c in CHAINS}
    paths = {(c, a): [] for c in CHAINS for a in dm.ALL}
    usage = {}
    start = dict(rule=dm.START, weights=anchor)

    def incumbent(path):
        return path[-1]["after"] if path else start

    def advance(c, arm, offset, proposal, error, name):
        path = paths[c, arm]
        blocks, groups = fixed[c]

        def values(weights):
            return [data.average(keys, weights) for keys in groups[offset:offset+3]]

        item = dm.update(incumbent(path), proposal, error, anchor, blocks[offset:offset+3], values)
        path.append(dict(item, slot=name))
        return (error or item["rank"]["action"], error or item["upgrade"]["action"])

    for g in GENERATIONS:
        offset = 3*(g-1)
        work = []
        for c, arm, name in jobs(g):
            path = [] if g == 1 else paths[c, arm]
            facts = {} if g == 1 else dm.memory(c, arm, path, fixed[c][0][:offset], menu)
            q = dm.prompt(c, g, incumbent(path), anchor, menu, facts)
            args = folder, name, q, complete
            result = response(*args) if (folder/(name+".json")).exists() else None
            work.append((c, arm, name, args, result))
        if any(not w[-1] for w in work):
            check(not any((folder/(name+".json")).exists() for i in range(g+1, 6)
                          for _, _, name in jobs(i)), "Later attempt before missing slot")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            queued = [(c, a, n, result, None if result else pool.submit(response, *args))
                      for c, a, n, args, result in work]
            for c, a, n, result, future in queued:
                receipt, proposal, error = result or future.result()
                usage[n] = {k: receipt.get(k) for k in (
                    "version", "seconds", "total_tokens", "input_tokens", "output_tokens",
                    "cached_input_tokens", "reasoning_output_tokens", "reconnections", "https_retry")}
                usage[n]["error"] = error
                for arm in (dm.ARMS if g == 1 else (a,)):
                    actions = advance(c, arm, offset, proposal, error, n)
                if complete:
                    print(n, *actions, receipt.get("total_tokens"), flush=True)
        for c in CHAINS:
            control = panel.baseline(fixed[c][0][:offset], menu, anchor)
            advance(c, "empirical", offset, control, None, None)
        if complete and all(paths[c, a][-1]["error"] for c in CHAINS for a in dm.ARMS):
            raise RuntimeError("All slots failed. Keep receipts.")
    check(set(usage) == set(spec["slots"]), "Incomplete generation")
    verify(base/"decisions.json", dict(histories={f"{c}-{a}": v for (c, a), v in paths.items()},
                                       usage=usage), create=bool(complete))
    verify(lock, receipts.fingerprint(base), create=bool(complete))
    print(len(usage), "attempts", sum(r["total_tokens"] or 0 for r in usage.values()), "known tokens")
    return paths, design


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect", action="store_true")
    cli.add_argument("--workers", type=int, choices=range(1, 13), default=1)
    args = cli.parse_args()
    if args.collect:
        check(all(os.getenv(k, "local").strip().lower() == "local"
                  for k in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE"))
              and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Desktop only")
    collect(complete=runner.desktop.request if args.collect else None, workers=args.workers)
