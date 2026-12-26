"""Matched feedback, shuffled outcomes and current-state controls for Scientist."""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
import os
from pathlib import Path

from . import run_feedback as runner
from agent.scientist.evidence_lab import feedback_attribution as policy

BASE = runner.ROOT / "docs/rsi/attribution-study"
CHAINS = range(1, 7)
ARMS = ("truth", "sham", "state")
ALL = ARMS + ("empirical",)
check, save = runner.check, runner.save


def sha(text):
    return sha256(text.encode()).hexdigest()


def inputs(p):
    return runner.sha(p.read_bytes().replace(b"\r\n", b"\n"))


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=policy.unique)


def require_same(path, result, *, create):
    if create and not path.exists():
        save(path, result)
    check(read(path) == result, "Mismatch in " + path.name)


def pairs(later):
    undirected = ([(i, i + 4) for i in range(1, 5)] + [(0, i) for i in range(5, 9)]
                  + list(combinations(range(5, 9), 2))) if later else list(combinations(range(5), 2))
    return [[i, j] if int(sha(f"vf-rank|{i}|{j}")[:2], 16) % 2 == 0 else [j, i]
            for i, j in undirected]


def split(rows):
    by_family, topics = defaultdict(list), set()
    for r in rows:
        check(type(r["topic"]) is str and r["topic"] and r["topic"] not in topics, "Duplicate query")
        topics.add(r["topic"])
        check(type(r["family"]) is str and r["family"] and type(r["year"]) is int
              and 2014 <= r["year"] <= 2025, "Bad family or year")
        check(type(r["gold"]) is int and r["gold"] > 0 and type(r["hits"]) is list
              and len(r["hits"]) == 9 and all(type(h) is int and 0 <= h <= min(20, r["gold"])
                                            for h in r["hits"]), "Bad counts")
        by_family[r["family"]].append(r)
    early, late, mixed = [], [], []
    for name, group in sorted(by_family.items()):
        status = {r["year"] <= 2018 for r in group}
        (mixed if len(status) == 2 else early if True in status else late).append(name)
    return by_family, early, late, mixed


def groups(families, label):
    order = sorted(families, key=lambda x: sha(f"vf-trio|{label}|{x}"))
    used = len(order)//3*3
    return [order[i:i+3] for i in range(0, used, 3)], order[used:]


def trials(families, trios, changes):
    def gain(name, i, j):
        rows = families[name]
        return round(10000*sum(Fraction(r["hits"][j]-r["hits"][i], r["gold"])
                               for r in rows) / len(rows))
    return [[tuple(gain(name, i, j) for name in trio) for i, j in changes] for trio in trios]


def development(rows):
    families, early, late, mixed = split(rows)
    check(len(early) >= 144 and len(late) >= 90, "Insufficient disjoint families")
    blocks, shuffled, partitions = {}, {}, {}
    for chain in CHAINS:
        trios, omitted = groups(early, chain)
        blocks[chain], shuffled[chain] = [], []
        partitions[str(chain)] = dict(trios=trios, remainder=omitted)
        for b in range(8):
            block = trials(families, trios[b::8], pairs(False))
            blocks[chain].append(block)
            shuffled[chain].append([policy.shuffle(triple, f"{chain}|{b}|{i}")
                                    for i, triple in enumerate(block)])
    test_groups, remainder = groups(late, "test")
    design = dict(training=partitions, mixed=mixed, later=test_groups, remainder=remainder,
                  development_pairs=pairs(False), evaluation_pairs=pairs(True))
    return design, blocks, shuffled


def schedule(g):
    for c in CHAINS:
        offset = (c+g) % 3
        for arm in (("shared",) if g == 1 else ARMS[offset:]+ARMS[:offset]):
            yield c, arm, f"g{g}-c{c}-{arm}"


def plan(base, design):
    files = [base / "PROTOCOL.md", base / "cohort.json", Path(__file__),
             Path(__file__).with_name("attribution_corpus.py"), Path(__file__).with_name("score_attribution.py"),
             Path(policy.__file__), Path(runner.__file__), Path(runner.desktop.__file__),
             Path(policy.__file__).with_name("screening.py")]
    return dict(sha={p.relative_to(runner.ROOT).as_posix(): inputs(p) for p in files},
                model="gpt-6.3-astra", effort="ultra", timeout=360, design=design,
                slots=[s for i in range(1, 5) for _, _, s in schedule(i)])


def get(folder, slot, question, complete):
    path = folder / (slot+".json")
    row = read(path) if path.exists() or not complete else runner.invoke(path, slot, question, complete)
    check(row["id"] == slot and row["prompt"] == question and row["prompt_sha256"] == sha(question)
          and row["requested"] == "gpt-6.3-astra" and row["effort"] == "ultra", "Changed request")
    if isinstance(row.get("raw"), str):
        check(row["answer_sha256"] == sha(row["raw"]), "Changed response")
    for key in ("total_tokens", "input_tokens", "output_tokens", "cached_input_tokens", "reasoning_output_tokens"):
        check(row.get(key) is None or type(row[key]) is int and row[key] >= 0, "Invalid usage")
    if row.get("total_tokens") is not None:
        check(row["total_tokens"] == row["input_tokens"]+row["output_tokens"], "Token mismatch")
    if row.get("error"):
        return row, None, row["error"]
    try:
        return row, policy.parse(row.get("raw")), None
    except (TypeError, ValueError, RecursionError):
        return row, None, "invalid_program"


def state(path):
    return path[-1]["after"] if path else policy.INITIAL


def fingerprint(base):
    return dict(dispatch=inputs(base/"dispatch.json"),
                receipts={p.stem: inputs(p) for p in sorted((base/"calls").glob("*.json"))})


def collect(design, blocks, shuffled, *, base=BASE, complete=None, workers=1):
    cfg = plan(base, design)
    folder, lock = base/"calls", base/"locked.json"
    if lock.exists():
        complete = None
        require_same(lock, fingerprint(base), create=False)
    if complete:
        folder.mkdir(exist_ok=True)
        check((base/"dispatch.json").exists() or not list(folder.iterdir()), "Missing plan")
    require_same(base/"dispatch.json", cfg, create=bool(complete))
    check(all(p.name in {n+".json" for n in cfg["slots"]} and p.is_file() and not p.is_symlink()
              for p in folder.iterdir()), "Unresolved or extra attempt")
    paths = {(c, a): [] for c in CHAINS for a in ALL}
    usage = {}
    for g in range(1, 5):
        start = 2*(g-1)
        tasks = list(schedule(g))
        if any(not (folder/(n+".json")).exists() for c, a, n in tasks):
            check(not any((folder/(n+".json")).exists() for j in range(g+1, 5)
                          for c, a, n in schedule(j)), "Missing earlier receipt")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            pending = []
            for c, a, slot in tasks:
                current = policy.INITIAL if g == 1 else state(paths[c, a])
                history = (blocks[c][:start] if a == "truth" else shuffled[c][:start] if a == "sham" else [])
                question = policy.prompt(c, g, current, history)
                args = folder, slot, question, complete
                # Validate all existing receipts before reserving another attempt.
                pending.append((c, a, slot, get(*args) if (folder/(slot+".json")).exists() else None, args))
            jobs = [(c, a, n, row, None if row else pool.submit(get, *args))
                    for c, a, n, row, args in pending]
            for c, a, n, row, future in jobs:
                receipt, proposal, error = row or future.result()
                usage[n] = receipt
                for arm in (ARMS if g == 1 else [a]):
                    path = paths[c, arm]
                    new = policy.advance(state(path), proposal, blocks[c][start:start+2], error)
                    path.append(dict(new, slot=n))
                if complete:
                    print(n, error or new["action"], receipt.get("total_tokens"), flush=True)
        for c in CHAINS:
            path = paths[c, "empirical"]
            path.append(policy.advance(state(path), policy.empirical(blocks[c][:start]),
                                       blocks[c][start:start+2]))
        if complete and all(paths[c, a][-1]["error"] for c in CHAINS for a in ARMS):
            raise RuntimeError("Complete generation failed. Preserve all receipts.")
    check(set(usage) == set(cfg["slots"]), "Incomplete coverage")
    require_same(lock, fingerprint(base), create=bool(complete))
    return paths, usage


def run(base=BASE, *, complete=None, workers=1, open_test=False):
    if complete and open_test:
        raise ValueError("Separate training and evaluation")
    data = read(base/"cohort.json")["rows"]
    design, blocks, shuffled = development(data)
    paths, usage = collect(design, blocks, shuffled, base=base, complete=complete, workers=workers)
    audit = {key: [{k: row.get(k) for k in ("id", "error", "seconds", "version", "reconnections", "https_retry",
                                            "input_tokens", "output_tokens", "cached_input_tokens",
                                            "reasoning_output_tokens", "total_tokens")}
                   for name, row in usage.items() if name.endswith("-"+key)] for key in ("shared", *ARMS)}
    stored = dict(usage=audit, histories={f"{c}-{a}": v for (c, a), v in paths.items()})
    require_same(base/"decisions.json", stored, create=bool(complete))
    print(len(usage), "attempts", sum(v.get("total_tokens") or 0 for v in usage.values()), "known tokens")
    if not complete:
        from .score_attribution import score
        families = split(data)[0]
        scores = score(paths, trials(families, design["later"], pairs(True)))
        require_same(base/"results.json", scores, create=open_test)
        print("Evaluation verified")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--collect", action="store_true")
    mode.add_argument("--open-test", action="store_true")
    p.add_argument("--workers", type=int, choices=range(1, 13), default=1)
    opts = p.parse_args()
    if opts.collect:
        check(all(os.getenv(k, "local").strip().lower() == "local"
                  for k in ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE"))
              and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Desktop only")
    run(complete=runner.desktop.request if opts.collect else None, open_test=opts.open_test, workers=opts.workers)
