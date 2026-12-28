"""One predeclared delivery per line, arm and wave with exact replay."""
import json
from pathlib import Path
import sys
import traceback

from rounds import (HERE, LIB, ARMS, PANEL, G0, Program, Versions, acquire, history,
                    need, pack, sha, save, summary, trace)
from brief import FIELDS, decode, prompt

sys.path.insert(0, str(HERE.parent/"catalog-review"))
import adapter


def pin():
    paths = [HERE/name for name in ("writer.py", "rounds.py", "brief.py", "design_check.py",
                                    "PROTOCOL.md", "transfer.py")]
    paths.extend(LIB/"agent/scientist/evidence_lab"/name for name in (
        "reading_editor.py","active_screening.py","return_policy.py","offline_replay.py"))
    paths.extend(HERE.parent/k for k in ("catalog-review/access.py", "catalog-review/adapter.py",
                                         "reading-edits/projection.py", "reading-edits/inventory.py"))
    return sha(pack({p.name:sha(p.read_bytes()) for p in paths} | {"panel":PANEL}))


def rollout(program, states, wave, g, line, arm):
    need(len(states) == len(wave) == 8)
    result, readings, exposures = [], [], []
    for i, (state, stream) in enumerate(zip(states, wave)):
        seed = 410000 + 1000*line + 10*g + i
        session, updated, scores, changed = acquire(
            program, state, stream, 2, seed, shuffle=seed+100000 if arm=="shuffled" else None,
            verify=True)
        item = summary(session, updated, scores)
        result.append(updated)
        readings.append(item)
        exposures.append(dict(readings=trace(session), flipped=changed, summary=item))
    return result, readings, exposures


def run(send, record):
    keys = [(line, arm) for line in range(3) for arm in ARMS]
    policies = {key:G0 for key in keys}
    states = {key:[Versions() for _ in range(8)] for key in keys}
    paths = {key:dict(line=key[0], arm=key[1], programs=[G0.export()], status=[]) for key in keys}
    for g, wave in enumerate(history(), 1):
        requests = {}
        for key in keys:
            line, arm = key
            program = policies[key]
            states[key], rows, exposures = rollout(program, states[key], wave, g, line, arm)
            body = prompt(program, [] if arm == "blind" else rows)
            case = f"step-{g}-{line}-{arm}"
            requests[key] = case, body, FIELDS, decode
            record(dict(case=case, exposures=exposures, request=sha(body.encode())))
        for turn in range(3):
            group = [(i, ARMS[(i+turn+g-1)%3]) for i in range(3)]
            jobs = [requests[key] for key in group]
            deliveries = send(jobs)
            need(len(deliveries) == 3)
            for key, job, row in zip(group, jobs, deliveries):
                need(row["case"] == job[0] and row["request"] == sha(job[1].encode()))
                need(row["requested"] == "gpt-6.3-astra" and row["effort"] == "ultra")
                status = row["status"]
                need(status in ("valid","failed_delivery","invalid_expression"))
                need((status == "valid") == (row["rule"] is not None))
                if status == "valid":
                    policies[key] = Program(row["rule"])
                paths[key]["programs"].append(policies[key].export())
                paths[key]["status"].append(status)
    return list(paths.values())


def reconstruct(receipts, events):
    received, exposed = iter(receipts), iter(events)

    def check(event):
        need(pack(event) == pack(next(exposed, None)))

    programs = run(lambda jobs: [next(received) for _ in jobs], check)
    need(next(received, None) is None and next(exposed, None) is None)
    return programs


def dispatch(out, signature):
    out = Path(out).resolve()
    need(signature == pin() and not out.exists())
    need(HERE.parents[2] not in (out, *out.parents))
    history()
    out.mkdir()
    (out/"private").mkdir()
    ledger = out/"requests.jsonl"
    events = out/"exposures.jsonl"
    save(out/"reserved.json", dict(methods=signature, panel=PANEL, utc=adapter.now()))
    try:
        meter = adapter.runtime()

        def send(jobs):
            need(pin() == signature)
            return adapter.wave(meter, jobs, ledger)

        def record(data):
            with events.open("ab") as f:
                f.write(adapter.wire(data))

        programs = run(send, record)
        need(pin() == signature)
        requests = adapter.accounting(ledger)
        results = dict(methods=signature, panel=PANEL, programs=save(out/"programs.json", programs),
                       requests=requests, attempts=sha((out/"attempts.jsonl").read_bytes()),
                       exposures=sha(events.read_bytes()), utc=adapter.now())
        print("Programs", save(out/"programs.lock", results), flush=True)
    except BaseException as error:
        info = dict(kind=type(error).__name__, utc=adapter.now(),
                    lines=[x.lineno for x in traceback.extract_tb(error.__traceback__)])
        save(out/"halted.json", info)
        print("Halt", info, flush=True)
        raise SystemExit(1) from None


if __name__ == "__main__":
    dispatch(*sys.argv[1:])
