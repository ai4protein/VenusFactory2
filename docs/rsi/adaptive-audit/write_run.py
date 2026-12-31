"""Local writing process. Requires the exact prospective plan key for every invocation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import sys

import local_client as c
import paper_access as a
import request_log as log
from rank_data import digest, need, pack
from transport import append, lines, write


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def blocked():
    for f in (*a.phases("support"), *a.phases("endpoint"), a.ARCHIVE, *log.PUBLIC):
        for candidate in (f, a.SHARDS / f.name):
            try:
                candidate.read_bytes()
            except PermissionError:
                continue
            raise ValueError("late access")


def assess(key, gate):
    a.ensure_no_late()
    a.clear((a.ARCHIVE, *log.PUBLIC))
    x = log.locked(key)
    recorded = a.read(a.LAUNCH)
    probed = gate.probe()
    need(probed == recorded)
    return x


def terminal(batch, responses, start, executable, started):
    final = dict(event="terminal", index=start["index"], plan=start["plan"], utc=utc(),
                 responses=[digest(pack(r)) for r in responses], executable=executable,
                 started=sorted(started))
    log.verify_batch(start["index"], start, final, batch, responses, start["plan"])
    return final


def prefix(meter, x, key):
    """Resume only at a reconciled boundary. A reserved turn never runs twice."""
    history = lines(log.LOG)
    need(history and len(history) % 2 == 0 and len(history) <= 2*len(x.order))
    occupied = {log.LOG}
    for i in range(0, len(history), 2):
        calls = x.next()
        outcomes = [c.recover(meter, item) for item in calls]
        log.verify_batch(x.index, history[i], history[i+1], calls, outcomes, key)
        x.advance(outcomes)
        occupied.update(c.destination(job) for job, _ in calls)
    need(occupied == set(a.AUTHOR.iterdir()))
    return history


def launch(meter, gate, x, key, resume):
    if resume:
        prefix(meter, x, key)
    else:
        a.clear((a.AUTHOR,))
        a.AUTHOR.mkdir()
    meter.delivery._Turn = c.observed_type(meter)
    while x.index < len(x.order):
        batch = x.next()
        need(not gate.allowed)
        for job, _ in batch:
            dest = c.destination(job)
            a.clear((dest, dest.with_suffix(".pending")))
        signature = c.binary(Path(gate.exe))
        need(signature == a.read(a.LAUNCH)["executable"])
        reserve = dict(event="reserved", index=x.index, utc=utc(), cases=log.expected(batch),
                       executable=signature, plan=key)
        append(log.LOG, reserve)
        keys = [j.key for j, _ in batch]
        gate.start_batch(keys)
        print("reserved", x.index+1, *keys, flush=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            calls = [pool.submit(gate.issue, meter, item) for item in batch]
            for future in calls:
                future.result()
        gate.allowed.clear()
        end_exe = c.binary(Path(gate.exe))
        outcomes = [c.recover(meter, item) for item in batch]
        end = terminal(batch, outcomes, reserve, end_exe, gate.started.intersection(keys))
        append(log.LOG, end)
        for row in outcomes:
            print(row["case"], row["status"], "tokens", row["usage"]["total_tokens"],
                  "reconnects", row["reconnects"], "issues", row["issues"], flush=True)
        x.advance(outcomes)
        need(end_exe == signature, "client changed during a batch")
        if any(c.TERMINAL.intersection(r["issues"]) for r in outcomes):
            raise RuntimeError("review terminal client event before any remaining slots")
    print("closed", x.index, "batches", digest(pack(x.summary())), flush=True)


def procedure(args):
    if args == ["--probe"]:
        meter = c.runtime()
        gate = c.Gate(meter)
        a.clear((a.LAUNCH, a.AUTHOR, a.WRITING, a.ARCHIVE))
        sys.addaudithook(a.guard(c.DEPS, (a.LAUNCH,), None, gate.process))
        claim = gate.probe()
        write(a.LAUNCH, claim)
        print(claim["cli"], claim["turns"], a.fp(a.LAUNCH))
        return
    inputs = log.environment()
    if args == ["--plan"]:
        sys.addaudithook(a.guard(inputs, (a.WRITING,)))
        blocked()
        a.ensure_no_late()
        a.clear((a.AUTHOR, a.WRITING, a.ARCHIVE, *log.PUBLIC))
        state = log.load()
        write(a.WRITING, log.contract(state))
        print("writing plan", a.fp(a.WRITING))
        return
    need(len(args) == 2 and args[0] in ("--ready", "--begin", "--resume"))
    need(a.hexadecimal(args[1]))
    meter = c.runtime()
    gate = c.Gate(meter)
    inputs.append(a.WRITING)
    folder = a.AUTHOR if args[0] != "--ready" else None
    sys.addaudithook(a.guard(inputs, folder=folder, dispatch=gate.process))
    blocked()
    state = assess(args[1], gate)
    if args[0] == "--ready":
        need(gate.probes == 3 and gate.turns == 0)
        print("verified", len(state.order), "batches, no calls")
        return
    launch(meter, gate, state, args[1], args[0] == "--resume")


if __name__ == "__main__":
    procedure(sys.argv[1:])
