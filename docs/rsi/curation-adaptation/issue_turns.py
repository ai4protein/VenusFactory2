"""Explicit local writing steps. A reservation is durable before any client starts."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

import history_book as h
from history_book import PROBE, PLAN, PUBLIC, ARCHIVE, append, client, need, write
from index_inputs import home, pack, read, sha, store


def earlier():
    client.a.clear((*PUBLIC, ARCHIVE, h.SUPPORT, home() / "observations_labels.json",
                    home() / "endpoints_labels.json"))


def fresh():
    earlier()
    client.a.clear((h.location(),))


def verify(meter, state, key, binary, finish=False):
    """Rebuild every message in sequence before accepting any terminal projection."""
    folder = h.location()
    ledger = folder / h.EVENTS
    log = h.lines(ledger)
    need(0 <= len(log) <= 2 * len(state.jobs))
    need((len(log) % 2 == 1) == finish)
    used = {folder / "run.lock"}
    accumulated = []
    if ledger.exists():
        used.add(ledger)
    for pos in range(0, len(log), 2):
        batch = state.next()
        gap = pos + 1 == len(log)
        start = log[pos]
        need(h.previous.expected(batch) == start["cases"])
        rows = [h.recover(meter, item, key, True) for item in batch]
        if gap:
            need(finish)
            close = h.final(start, rows, binary, None)
        else:
            close = log[pos + 1]
            need(close["started"] is None or not any(r["interruption"] for r in rows))
        h.reconcile(state, start, close, rows, key, binary)
        if gap:
            append(ledger, close)
        accumulated.extend(rows)
        for job, _ in batch:
            path = h.destination(job)
            for f in (path, path.with_suffix(".pending")):
                if f.exists():
                    used.add(f)
    need(used == set(folder.iterdir()), "unaccounted files in private directory")
    return accumulated


def conduct(meter, gate, state, key, binary):
    log = h.location() / h.EVENTS
    meter.delivery._Turn = client.observed_type(meter)
    while state.index < len(state.jobs):
        batch = state.next()
        targets = [job.key for job, _ in batch]
        for job, _ in batch:
            path = h.destination(job)
            client.a.clear((path, path.with_suffix(".pending")))
        need(client.binary(Path(gate.exe)) == binary and not gate.allowed)
        opening = h.reservation(state, key, binary)
        append(log, opening)
        gate.start_batch(targets)
        print("reserved", state.index + 1, *targets, flush=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            attempts = [pool.submit(gate.issue, meter, item) for item in batch]
            for future in attempts:
                future.result()
        gate.allowed.clear()
        outcomes = [h.recover(meter, item, key) for item in batch]
        end = h.final(opening, outcomes, client.binary(Path(gate.exe)), gate.started.intersection(targets))
        h.reconcile(state, opening, end, outcomes, key, binary)
        append(log, end)
        for row in outcomes:
            print(row["case"], row["status"], "tokens", row["usage"]["total_tokens"],
                  "reconnects", row["reconnects"], "issues", row["issues"], flush=True)
        if h.cutoff(outcomes):
            raise RuntimeError("terminal issue, review before continuing")
    print("closed", state.index, sha(pack(state.result())), flush=True)


def summarize(state, outcomes, key, create):
    need(state.index == 52 and len(outcomes) == h.w.SLOTS)
    events = h.lines(h.location() / h.EVENTS)
    need(len(events) == 104)
    account = h.account(outcomes)
    result = state.result()
    files = [b"".join(map(pack, outcomes)), b"".join(map(pack, events)), pack(result), pack(account)]
    metadata = dict(plan=key, records={p.name: sha(b) for p, b in zip(PUBLIC, files, strict=True)})
    seal = pack(metadata)
    for path, data in zip(PUBLIC, files, strict=True):
        store(path, data, create)
    store(ARCHIVE, seal, create)
    print("verified", sha(seal), "aggregate", pack(account["aggregate"]).decode().strip(), flush=True)


def probe():
    meter = client.runtime()
    gate = h.Gate(meter)
    fresh()
    client.a.clear((PROBE, PLAN))
    h.protect(client.DEPS, (PROBE,), dispatch=gate.process)
    claim = gate.probe()
    h.previous.setup(claim)
    write(PROBE, claim)
    print("client", claim["cli"], "model turns", gate.turns, "sha256", sha(read(PROBE)))


def procedure(args):
    if args == ["--probe"]:
        probe()
        return
    files = h.authorized()
    inputs = [*files, *(home() / k for k in h.FILES), PROBE]
    if args == ["--plan"]:
        fresh()
        client.a.clear((PLAN,))
        h.protect(inputs, (PLAN,))
        state = h.w.Schedule(*h.w.sources())
        write(PLAN, h.plan(state, files))
        print("locked", sha(read(PLAN)))
        return
    need(len(args) == 2 and client.a.hexadecimal(args[1]))
    mode, key = args
    need(mode in ("--ready", "--begin", "--resume", "--reconcile", "--record", "--check"))
    meter = client.runtime()
    launch = mode in ("--ready", "--begin", "--resume")
    gate = h.Gate(meter) if launch else None
    if mode == "--check":
        inputs += [*PUBLIC, ARCHIVE]
    else:
        earlier()
    if mode in ("--begin", "--ready"):
        fresh()
    outputs = (*PUBLIC, ARCHIVE) if mode == "--record" else ()
    h.protect([*inputs, PLAN], outputs, receipts=mode != "--ready",
              dispatch=gate.process if launch else None)
    state = h.locked(key, files)
    binding = client.a.read(PROBE)
    if launch:
        need(gate.probe() == binding)
    binary = binding["executable"]
    if mode == "--ready":
        need(gate.probes == 3 and gate.turns == 0)
        print("preflight", len(state.jobs), "batches", gate.turns, "turns")
        return
    folder = h.location()
    if mode == "--begin":
        folder.mkdir(mode=0o700)
    need(folder.is_dir())
    with h.exclusive(folder / "run.lock"):
        outcomes = verify(meter, state, key, binary, finish=mode == "--reconcile")
        if mode in ("--record", "--check"):
            summarize(state, outcomes, key, mode == "--record")
        elif mode == "--reconcile":
            print("reconciled only", state.index, "batches", len(outcomes), "slots")
        else:
            need(not h.cutoff(outcomes), "terminal client event")
            need(mode != "--begin" or not outcomes)
            conduct(meter, gate, state, key, binary)


if __name__ == "__main__":
    procedure(sys.argv[1:])
