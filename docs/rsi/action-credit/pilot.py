"""Generate and audit the offline development trajectories."""
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import os
import secrets

import bank
import instrument
from bank import ac, check, HERE
from scripts.evidence_lab import run_feedback as runner

MAIN = ("inherit", "sham", "restart")
EXTRA = ("repeat", "resetdraw")
PROFILE = dict(requested="gpt-6.3-astra", effort="ultra", timeout=360, limit=8000,
               generations=5, paths=4, workers=4, arms=MAIN+EXTRA)
FIELDS = {"hypothesis", "rationale", "falsifier", "program"}
COUNTERS = ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens",
            "reasoning_output_tokens")


def read(path):
    check(path.is_file() and not path.is_symlink(), "Missing or indirect record")
    return json.loads(path.read_bytes(), object_pairs_hook=ac.r.unique)


def digest(path):
    check(path.is_file() and not path.is_symlink(), "Indirect source")
    return runner.sha(path.read_bytes().replace(b"\r\n", b"\n"))


def wire(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False)


def sources():
    deps = [HERE/f for f in ("PROTOCOL.md", "DESIGN.md", "instruction.txt", "pilot.py",
                              "audit_cost.py", "bank.py", "evaluation.py")]
    deps += [Path(m.__file__) for m in (ac, ac.r, ac.r.s, ac.r.m, runner, runner.desktop,
             runner.notebook, runner.prompts, bank.p, bank.p.o, bank.p.o.e)]
    deps += [Path(instrument.__file__), HERE.parent/"salience-study"/"support.py"]
    deps += [Path(ac.__file__).with_name("screening.py"),
             Path(runner.desktop.__file__).with_name("accounting.py")]
    return {f.relative_to(runner.ROOT).as_posix(): digest(f) for f in deps}


def register(base=HERE):
    check(not any((base/x).exists() for x in ("registration.json", "calls", "ledger.json",
                                              "sealed.json", "results.json")), "Existing study")
    _, prior = bank.load()
    plan = dict(time=runner.utc(), seed=secrets.token_hex(32), sources=sources(),
                profile=PROFILE, development=prior)
    runner.save(base/"registration.json", plan)


def request(text, slot, path, provider):
    if path.exists():
        row = read(path)
    else:
        check(provider is not None and not path.with_suffix(".pending").exists(),
              "Missing or interrupted call")
        row = runner.invoke(path, slot, text, provider)
    check((row["prompt"], row["id"], row["prompt_sha256"]) ==
          (text, slot, runner.sha(text.encode())), "Prompt differs")
    check((row["requested"], row["effort"]) == ("gpt-6.3-astra", "ultra"), "Wrong profile")
    check(row.get("actual_model") in (None, PROFILE["requested"])
          and not row.get("model_unavailable"), "Unavailable or mismatched backend")
    values = [row.get(k) for k in COUNTERS]
    check(all(v is None or type(v) is int and v >= 0 for v in values), "Invalid token fields")
    i, o, total, c, r = values
    check(total == (None if i is None or o is None else i+o) and
          (c is None or i is None or c <= i) and (r is None or o is None or r <= o),
          "Token totals differ")
    err, raw, child = row.get("error"), row.get("raw"), None
    if isinstance(raw, str):
        check(row["answer_sha256"] == runner.sha(raw.encode()), "Changed response")
        check(len(raw) <= PROFILE["limit"] or err == "oversize_response", "Length violation")
    check(err != "timeout" or raw is None and "exit" not in row, "Timeout without interruption")
    if not err:
        check(row.get("exit") == 0 and type(raw) is str, "Undeclared failure")
        try:
            obj = json.loads(raw, object_pairs_hook=ac.r.unique)
            if (type(obj) is not dict or set(obj) != FIELDS or
                    any(type(v) is not str or not v.strip() for v in obj.values())):
                raise ValueError("Schema")
            child = wire(ac.parse(obj["program"]))
        except (ValueError, TypeError, RecursionError):
            err = "invalid_formula"
    keys = COUNTERS + ("cost_usd", "seconds", "reconnections", "https_retry", "version",
                       "actual_model", "exit", "exception_type")
    return child, dict({k: row.get(k) for k in keys}, error=err)


def prompt(head, parent, observations):
    return head + "\nPrior updater\n" + parent + "\nReference batches\n" + wire(observations)


def allocate(g, past, observations, head, seed):
    jobs, links = {}, {}
    for path in range(4):
        for arm in MAIN + (EXTRA if g == 5 else ()):
            lineage = {"repeat": "inherit", "resetdraw": "restart"}.get(arm, arm)
            key = f"{path}-{lineage}"
            parent = (past[key][-1]["installed"] if g > 1 and lineage != "restart"
                      else wire(ac.parse(ac.SIGNED)))
            slot = f"g{g}-p{path}-" + ("common" if g == 1 else arm)
            text = prompt(head, parent, observations["sham" if arm == "sham" else "linked"])
            check(jobs.setdefault(slot, text) == text, "Unexpected shared delivery")
            links[f"{path}-{arm}"] = (slot, parent)
    order = sorted(jobs, key=lambda k: hashlib.sha256((seed+k).encode()).digest())
    return {key: jobs[key] for key in order}, links


def means(actions, data):
    def avg(values):
        return sum(values, Fraction(0))/len(values)
    return [avg([avg(v) for v in group.values()])/400_000
            for group in bank.scores(actions, data).values()]


def install(parent, child, data, history, *, extra=False):
    row = dict(parent=parent, submitted=child, installed=parent, vote=None, audit=None)
    if child is None or extra:
        return row

    def score(program):
        current = ac.Update("original", program, history)
        return means(ac.votes(current, data.offers), data)

    gains = [new-old for new, old in zip(score(child), score(parent), strict=True)]
    check(len(gains) == 4, "Installation period count")
    x, y, b, c = gains
    act = "R" if x+y <= 0 else "W" if x+y+b <= 0 else "A"
    realized = {"R": Fraction(), "W": b/2, "A": (b+c)/2}[act]
    regret = max(Fraction(), b/2, (b+c)/2)-realized
    row.update(vote=act, installed=child if act == "A" else parent,
               audit=dict(periods=list(map(str, gains)), realized=str(realized), regret=str(regret),
                          terminal_wrong=bool(c < 0 if act == "A" else c > 0)))
    return row


def freeze(base, ledger, live):
    for name in ("ledger.json", "sealed.json"):
        if name == "sealed.json":
            files = [base/"registration.json", base/"ledger.json", *sorted((base/"calls").iterdir())]
            record = {f.relative_to(base).as_posix(): digest(f) for f in files}
        else:
            record = ledger
        if live and not (base/name).exists():
            runner.save(base/name, record)
        check(read(base/name) == record, "Broken replay for " + name)


def collect(base, batch, seed, provider=None):
    folder = base/"calls"
    live = provider is not None
    if live:
        check(not (base/"sealed.json").exists(), "Closed")
        if (base/"ledger.json").exists():
            provider = None
        folder.mkdir(exist_ok=True)
    check(folder.is_dir() and not folder.is_symlink() and
          all(p.suffix == ".json" and p.is_file() and not p.is_symlink()
              for p in folder.iterdir()), "Unexpected or interrupted receipt")
    seen = {p.stem for p in folder.iterdir()}
    check(not seen - {f"g{g}-p{i}-{a}" for i in range(4) for g in range(1, 6)
                      for a in (("common",) if g == 1 else MAIN + (EXTRA if g == 5 else ()))},
          "Unexpected request ID")
    usage, lines, orders, observations, changes = {}, {}, [], dict(linked=[], sham=[]), []
    head = (HERE/"instruction.txt").read_text(encoding="utf-8")
    for g in range(1, 6):
        prompt_data = batch(0, [g-1])
        linked = bank.evidence("original", prompt_data, "linked")
        sham = bank.evidence("original", prompt_data, "linked" if g == 1 else "reassigned")
        observations["linked"].append(bank.notes(linked))
        observations["sham"].append(bank.notes(sham))
        changes.append(dict(moved=sum(a.c != b.c for a, b in zip(linked, sham, strict=True)),
                            summary_changed=bank.notes(linked) != bank.notes(sham)))
        jobs, links = allocate(g, lines, observations, head, seed)
        changes[-1]["identical_prompt"] = [
            jobs[links[f"{j}-inherit"][0]] == jobs[links[f"{j}-sham"][0]] for j in range(4)]
        order = list(jobs)
        orders.append(order)
        replies = {}
        for i in range(0, len(order), 4):
            wave = order[i:i+4]
            check(not seen.difference(wave) or set(wave) <= seen, "Skipped receipt")
            todo = [k for k in wave if k not in seen]
            for k in wave:
                if k in seen:
                    replies[k], usage[k] = request(jobs[k], k, folder/(k+".json"), None)
            seen.difference_update(wave)
            with ThreadPoolExecutor(max_workers=4) as pool:
                pending = {k:pool.submit(request, jobs[k], k, folder/(k+".json"), provider) for k in todo}
                for k, work in pending.items():
                    replies[k], usage[k] = work.result()
            if live:
                print("generation", g, "requests", len(usage), "errors",
                      sum(bool(v["error"]) for v in usage.values()), flush=True)
        calibration = bank.evidence("original", batch(0, [g+4]), "linked")
        data = batch(1, range(10+4*(g-1), 10+4*g))
        for key, (slot, parent) in links.items():
            trial = install(parent, replies[slot], data, calibration, extra=key.split("-")[1] in EXTRA)
            lines.setdefault(key, []).append(dict(slot=slot, generation=g, **trial))
    check(not seen and len(usage) == 60 and sum(map(len, lines.values())) == 68, "Unmatched calls")
    ledger = dict(usage=usage, lines=lines, orders=orders, changes=changes)
    freeze(base, ledger, live)
    return ledger


def run(live=False):
    plan = read(HERE/"registration.json")
    batch, report = bank.load()
    check(plan["sources"] == sources() and wire(plan["profile"]) == wire(PROFILE)
          and wire(report) == wire(plan["development"]), "Design drift")
    check(len(plan["seed"]) == 64 and bytes.fromhex(plan["seed"]).hex() == plan["seed"], "Seed")
    if live:
        check(Path(os.environ.get("CODEX_APP_RUNTIME_CLI_PATH", "")).is_file()
              and all(os.getenv(k, "local").strip().lower() == "local" for k in
                      ("WEBUI_V2_MODE", "VENUSFACTORY_RUNTIME_MODE")), "Local Codex only")
    return collect(HERE, batch, plan["seed"], instrument.request if live else None)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--register", action="store_true")
    group.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    if args.register:
        register()
    else:
        run(args.collect)
    print("Validated")
