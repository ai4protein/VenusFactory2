"""Run the locked paired proposal experiment or reproduce every stored decision offline."""
from __future__ import annotations

import argparse
import concurrent.futures as cf
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from agent.scientist.evidence_lab import feedback as fb, notebook, prompts
from agent.scientist.literature_fallback import desktop
from agent.scientist.literature_fallback.accounting import save

BASE = ROOT / "docs/rsi/feedback-study"
SERIES = [(p, e, n) for p in fb.PANELS for e in fb.ENDPOINTS for n in (1, 2)]
FIELDS = prompts.FIELDS["scientist"]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(data):
    return sha256(data).hexdigest()


def key(task):
    return "-".join(map(str, task))


def slot(task, arm, generation):
    label = "shared" if generation == 1 else arm
    return f"{key(task)}-{generation}-{label}"


def jobs(generation):
    for task in SERIES:
        order = fb.ARMS if (task[-1]+generation) % 2 else fb.ARMS[::-1]
        for arm in order[:1 if generation == 1 else 2]:
            yield task, arm


def protocol(base, design=None):
    source = base if design is None else base.parent
    files = {p.name: sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in (base / "PROTOCOL.md", source / "records.csv",
             source / "provenance.json", Path(fb.__file__), Path(fb.engine.__file__),
             Path(prompts.__file__), Path(desktop.__file__))}
    if design:
        for p in (Path(design.__file__), Path(__file__)):
            files[p.name] = sha(p.read_bytes().replace(b"\r\n", b"\n"))
    schedule = design.jobs if design else jobs
    return dict(inputs=files, requested=notebook.MODEL, effort="ultra", timeout=360,
                schedule=[list(x) for x in fb.SCHEDULE], probes=fb.engine.BUDGET,
                order=[slot(t, a, i) for i in range(1, 5) for t, a in schedule(i)])


def parse(row):
    if row.get("error"):
        return None, row["error"]
    try:
        return prompts.parse("scientist", row.get("raw")), None
    except (ValueError, RecursionError, KeyError, TypeError):
        return None, "invalid_response"


def invoke(path, name, prompt, complete):
    """One exclusive reservation. Never redo an ambiguous or interrupted request."""
    pending = path.with_suffix(".pending")
    started = time.monotonic()
    row = dict(id=name, started=utc(), requested=notebook.MODEL, effort="ultra",
               actual_model=None, input_tokens=None, output_tokens=None, total_tokens=None, cost_usd=None,
               prompt_sha256=sha(prompt.encode()), prompt=prompt)
    save(pending, row)
    try:
        row["raw"] = complete(row, prompt, FIELDS, evidence=True)
        if not isinstance(row["raw"], str):
            row.setdefault("error", "empty_response")
        elif len(row["raw"]) > 8000:
            row["error"] = "oversize_response"
        if isinstance(row["raw"], str):
            row["answer_sha256"] = sha(row["raw"].encode())
    except Exception as exc:
        row.update(error="transport_exception", exception_type=type(exc).__name__)
    row.update(finished=utc(), seconds=round(time.monotonic() - started, 3))
    save(path, row)
    pending.unlink()
    return row


def process(base, task, arm, generation, history, complete=None, design=None):
    rule = design or fb
    rows = fb.load(base if design is None else base.parent, *task[:2])
    prompt = rule.question(rows, task[1], history, arm)
    name = slot(task, arm, generation)
    path = base / "calls" / (name + ".json")
    if path.exists():
        row = json.loads(path.read_bytes())
    elif complete is not None:
        row = invoke(path, name, prompt, complete)
    else:
        raise FileNotFoundError(name)
    check(row["id"] == name and row["prompt"] == prompt and row["prompt_sha256"] == sha(prompt.encode()),
          "Broken model request: " + name)
    check(row["requested"] == notebook.MODEL and row["effort"] == "ultra", "Wrong model profile")
    if isinstance(row.get("raw"), str):
        check(row["answer_sha256"] == sha(row["raw"].encode()), "Modified response")
    if row.get("total_tokens") is not None:
        check(row["total_tokens"] == row["input_tokens"] + row["output_tokens"], "Token mismatch")
    answer, error = parse(row)
    trial = rule.evaluate(rows, history, answer, error)
    trial["slot"] = name
    return trial, row


def run(base=BASE, *, complete=None, workers=1, design=None):
    series = design.SERIES if design else SERIES
    schedule = design.jobs if design else jobs
    files = base / "calls"
    if complete is not None:
        files.mkdir(exist_ok=True)
    plan = base / "dispatch.json"
    if complete is not None and not plan.exists():
        save(plan, protocol(base, design))
    check(json.loads(plan.read_bytes()) == protocol(base, design), "Input or execution policy changed")
    histories = {(t, a): [] for t in series for a in fb.ARMS}
    receipts = {}
    for generation in range(1, len(fb.SCHEDULE)+1):
        with cf.ThreadPoolExecutor(max_workers=workers) as pool:
            pending = {pool.submit(process, base, t, a, generation, histories[t, a], complete, design): (t, a)
                       for t, a in schedule(generation)}
            for future in cf.as_completed(pending):
                task, arm = pending[future]
                result, row = future.result()
                receipts[row["id"]] = row
                for a in fb.ARMS if generation == 1 else (arm,):
                    histories[task, a].append(result)
                if complete:
                    print(result["slot"], result["decision"], result["reason"], row.get("total_tokens"), flush=True)
        if complete and all(x["decision"] == "failed" for h in histories.values() for x in h[-1:]):
            raise RuntimeError("No valid proposals this generation. Inspect receipts before resuming.")
    check(set(receipts) == {f.stem for f in files.glob("*.json")}, "Unexpected additional attempt")
    lock = dict(plan=sha(plan.read_bytes()), attempts={
        name: sha((files / (name+".json")).read_bytes()) for name in sorted(receipts)})
    path = base / "locked.json"
    if complete and not path.exists():
        save(path, lock)
    check(json.loads(path.read_bytes()) == lock, "Locked attempts changed")
    print("verified", len(receipts), "calls,", sum(r.get("total_tokens") or 0 for r in receipts.values()),
          "known tokens,", sum(r.get("total_tokens") is None for r in receipts.values()), "unmetered")
    return histories, receipts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true", help="Spend desktop inference quota for unattempted slots")
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--directory", default=BASE, type=Path)
    parser.add_argument("--original", action="store_true", help="Use the separate follow-up protocol")
    args = parser.parse_args()
    design = None
    if args.original:
        if __package__:
            from . import original as design
        else:
            import original as design
        if args.directory == BASE:
            args.directory = design.BASE
    if args.collect:
        check(os.getenv("WEBUI_V2_MODE", "local").strip().lower() == "local" and
              os.getenv("VENUSFACTORY_RUNTIME_MODE", "local").strip().lower() == "local"
              and os.getenv("CODEX_APP_RUNTIME_CLI_PATH"), "Private desktop only")
    run(args.directory, complete=desktop.request if args.collect else None, workers=args.workers, design=design)
