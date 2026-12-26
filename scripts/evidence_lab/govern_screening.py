"""Four matched governance generations using only the 38 development families."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import combinations
import json
import os
from pathlib import Path

from . import screen_trials as t
from .screen_release import seal
from agent.scientist.evidence_lab import governance_transfer as rules

BASE = t.BASE / "governance"
ARMS = ("history", "state")
check, save, digest = t.runner.check, t.runner.save, t.corpus.digest


def jobs(gen):
    for c in t.CHAINS:
        order = ARMS if (c+gen) % 2 else ARMS[::-1]
        for arm in (("shared",) if gen == 1 else order):
            yield c, arm, f"g{gen}-c{c}-{arm}"


def build(dev, paths):
    panels = [t.sc.primitive(i) for i in range(7)]
    changes = []
    for i, j in combinations(range(7), 2):
        if sha256(f"vf-dir|{i}|{j}".encode()).digest()[0] % 2:
            i, j = j, i
        changes.append((panels[i], panels[j]))
    for c in t.CHAINS:
        for trial in paths[c, "feedback"]:
            if trial["proposal"] is not None:
                changes.append((trial["parent"], trial["proposal"]))
    order = sorted({r.family for r in dev}, key=lambda f: sha256(("vf-block|" + f).encode()).hexdigest())
    blocks = [order[i::8] for i in range(8)]
    all_gains = []
    for parent, proposal in changes:
        p, q = t.sc.by_family(dev, parent), t.sc.by_family(dev, proposal)
        all_gains.append({f: q[f] - p[f] for f in order})
    return blocks, [[[d[f] for f in fs] for d in all_gains] for fs in blocks]


def plan(base, families):
    files = [base / "PROTOCOL.md", t.BASE / "locked.json", t.BASE / "external" / "cohorts.json",
             t.BASE / "external" / "PROTOCOL.md", Path(__file__), Path(rules.__file__),
             Path(__file__).with_name("score_governance.py"), Path(__file__).with_name("screen_directed.py"),
             Path(__file__).with_name("score_screening.py"), Path(t.sc.__file__), Path(t.runner.desktop.__file__)]
    return dict(sha={str(p.relative_to(t.runner.ROOT).as_posix()):
                     t.runner.sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in files},
                families=families, slots=[name for i in range(1, 5) for _, _, name in jobs(i)],
                requested="gpt-6.3-astra", effort="ultra", timeout=360)


def attempt(folder, name, question, complete):
    path = folder / (name + ".json")
    if path.exists():
        row = json.loads(path.read_bytes(), object_pairs_hook=t.sc.unique)
    elif complete:
        row = t.runner.invoke(path, name, question, complete)
    else:
        raise FileNotFoundError(path)
    check(row["id"] == name and row["prompt_sha256"] == t.runner.sha(question.encode())
          and row["prompt"] == question and row["requested"] == "gpt-6.3-astra" and row["effort"] == "ultra",
          "Request mismatch")
    if isinstance(row.get("raw"), str):
        check(row["answer_sha256"] == t.runner.sha(row["raw"].encode()), "Altered output")
    if row.get("total_tokens") is not None:
        check(row["total_tokens"] == row["input_tokens"] + row["output_tokens"], "Usage mismatch")
    if row.get("error"):
        return row, None, row["error"]
    try:
        return row, rules.parse(row.get("raw")), None
    except (ValueError, TypeError, RecursionError):
        return row, None, "invalid_program"


def state(history):
    return history[-1]["after"] if history else rules.INITIAL


def receipt_hashes(base):
    folder = base / "calls"
    return dict(plan=digest(base / "dispatch.json"), calls={p.stem: digest(p) for p in sorted(folder.glob("*.json"))})


def run(base=BASE, *, complete=None, workers=1):
    seal(t.BASE)
    histories, _ = t.run()
    families, panels = build(sum(t.load(t.BASE).values(), []), histories)
    cfg = plan(base, families)
    lock, dispatch, folder = base / "locked.json", base / "dispatch.json", base / "calls"
    if lock.exists():
        complete = None
        check(receipt_hashes(base) == json.loads(lock.read_bytes()), "Receipt changed")
    if complete:
        folder.mkdir(exist_ok=True)
        if not dispatch.exists():
            check(not list(folder.iterdir()), "Missing dispatch")
            save(dispatch, cfg)
    check(cfg == json.loads(dispatch.read_bytes()), "Protocol changed")
    check(all(p.suffix == ".json" and p.stem in cfg["slots"] and not p.is_symlink()
              for p in folder.iterdir()), "Ambiguous attempt")
    paths = {(c, a): [] for c in t.CHAINS for a in ARMS}
    calls = {}
    for gen in range(1, 5):
        tasks = list(jobs(gen))
        if any(not (folder / (s+".json")).exists() for _, _, s in tasks):
            check(not any((folder / (s+".json")).exists() for i in range(gen+1, 5) for _, _, s in jobs(i)),
                  "Missing earlier attempt")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            pending = []
            for c, a, name in tasks:
                history = paths[c, a] if gen != 1 else []
                q = rules.prompt(c, a, history, state(history))
                args = folder, name, q, complete
                if (folder / (name + ".json")).exists():
                    pending.append((c, a, name, attempt(*args), None))
                else:
                    pending.append((c, a, name, None, args))
            futures = [(c, a, name, result, pool.submit(attempt, *args) if args else None)
                       for c, a, name, result, args in pending]
            for c, a, name, result, future in futures:
                row, proposal, error = result if result else future.result()
                calls[name] = row
                for arm in (ARMS if gen == 1 else (a,)):
                    h = paths[c, arm]
                    v = rules.update(state(h), proposal, panels[2*gen-2:2*gen], error)
                    h.append(dict(v, slot=name))
                if complete:
                    print(name, error or v["action"], row.get("total_tokens"), flush=True)
        if complete and all(h[-1]["error"] for h in paths.values()):
            raise RuntimeError("Whole generation failed")
    check(set(calls) == set(cfg["slots"]), "Missing calls")
    hashes = receipt_hashes(base)
    if complete and not lock.exists():
        save(lock, hashes)
    check(hashes == json.loads(lock.read_bytes()), "Modified records")
    print(len(calls), "attempts", sum(x.get("total_tokens") or 0 for x in calls.values()), "known tokens")
    return paths, calls


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 13), default=1)
    args = parser.parse_args()
    if args.collect:
        check(all(os.getenv(k, "local").strip().lower() == "local"
                  for k in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE"))
              and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Desktop only")
    run(complete=t.runner.desktop.request if args.collect else None, workers=args.workers)
