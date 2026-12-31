"""Reconstruct the writing histories with no client calls, then archive numeric records."""
import sys

import local_client as c
import paper_access as a
import request_log as log
from rank_data import digest, need, pack
from transport import lines, write


def encode(items):
    return b"".join(map(pack, items))


def collect(key, private):
    state = log.locked(key)
    if private:
        meter = c.runtime()
        stream = lines(log.LOG)
        expected = {log.LOG, *(c.destination(job) for batch in state.order for job in batch)}
        need(set(a.AUTHOR.iterdir()) == expected)
    else:
        rows = lines(log.PUBLIC[0])
        need(len(rows) == c.book.SLOTS)
        stream = lines(log.PUBLIC[1])
    need(len(stream) == 2*len(state.order))
    seen = []
    for i in range(len(state.order)):
        calls = state.next()
        if private:
            batch = [c.recover(meter, item) for item in calls]
        else:
            batch = rows[3*i:3*i+3]
        start, end = stream[2*i:2*i+2]
        log.verify_batch(i, start, end, calls, batch, key)
        state.advance(batch)
        seen.extend(batch)
    summary = state.summary()
    usage = log.account(seen, stream, a.read(a.LAUNCH))
    return (encode(seen), encode(stream), pack(summary), pack(usage)), usage


def run(args):
    need(len(args) == 2 and args[0] in ("--publish", "--private", "--public"))
    op, token = args
    need(a.hexadecimal(token))
    fresh = op == "--publish"
    private = op != "--public"
    sources = [*log.environment(), a.WRITING]
    outputs = [*log.PUBLIC, a.ARCHIVE]
    if not fresh:
        sources += outputs
        outputs = []
    sys.addaudithook(a.guard(sources, outputs, folder=a.AUTHOR if private else None))
    if fresh:
        a.clear(outputs)
        a.ensure_no_late()
        key = token
    else:
        archive = a.read(a.ARCHIVE, token)
        key = archive["contract"]
    payload, usage = collect(key, private)
    for path, raw in zip(log.PUBLIC, payload, strict=True):
        need(len(raw) < 6_000_000)
        if fresh:
            with path.open("xb") as f:
                f.write(raw)
        need(path.read_bytes() == raw)
    record = dict(contract=key, public=a.fixed(log.PUBLIC), metered=usage["complete_metering"],
                  receipts=usage["overall"]["n"], executed=usage["started"],
                  binary_differences=len(usage["executable_differences"]),
                  version_differences=len(usage["client_differences"]))
    if fresh:
        write(a.ARCHIVE, record)
    need(pack(record) == a.ARCHIVE.read_bytes())
    print("verified writing history", op, digest(pack(record)))
    print(usage["overall"], flush=True)


if __name__ == "__main__":
    run(sys.argv[1:])
