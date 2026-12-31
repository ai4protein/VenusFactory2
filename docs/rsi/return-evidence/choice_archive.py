"""Store verified numerical decisions in small private groups before grading."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import islice
import json
import multiprocessing
import sys
import zlib

from archive_client import HERE, document, home, need, pack, put, read, sha
import assessment_inputs as sources
import paired_edits as trial
import status_tables

PATH = HERE / "opportunities.json"
STEPS = ("keyword", "title")
WIDTH = 8
WORKERS = 4
LOCAL = None


def folder():
    return home() / "choices"


def location(index):
    need(type(index) is int and index >= 0)
    return folder() / f"chunk-{index:05}.bin"


def start(actors):
    global LOCAL
    need(LOCAL is None)
    LOCAL = trial.Replays(*actors)


def make_index(job):
    number, inputs = job
    records = LOCAL.run(*inputs)
    return number, pack(records), trial.extremes(records)


def generate(actors, data, workers=WORKERS):
    """The worker gets only fit data, code, observed support and unmarked targets."""
    need(0 < workers <= 4 and set(data) == set(range(783, 783 + len(data))))
    items = ((k, data[k]) for k in sorted(data))
    with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"),
                             initializer=start, initargs=(actors,)) as pool:
        while part := list(islice(items, WIDTH)):
            ordered = list(pool.map(make_index, part))
            need([r[0] for r in ordered] == [j for j, _ in part])
            yield ordered


def encode(ordered):
    raw = b"".join(value for _, value, _ in ordered)
    need(0 < len(raw) < 128 * 1024 * 1024 and raw.count(b"\n") == len(ordered))
    return raw, zlib.compress(raw, 5)


def decode(compressed):
    reader = zlib.decompressobj()
    data = reader.decompress(compressed, 128 * 1024 * 1024)
    need(reader.eof and not reader.unused_data and not reader.unconsumed_tail)
    lines = data.splitlines(keepends=True)
    need(1 <= len(lines) <= WIDTH)
    for raw in lines:
        entry = json.loads(raw)
        need(pack(entry) == raw and len(entry) == 12)
        yield entry


def join(actors, panels, stream, sink, progress=False):
    records, exact, count = [], sha256(), 0
    domains = {j: name for name in STEPS for j in panels[name][0]}
    need(set(domains) == set(range(783, 783 + len(domains))))
    upper = {name: [] for name in STEPS}
    usage = {name: status_tables.Inventory() for name in STEPS}
    for number, ordered in enumerate(stream):
        raw, blob = encode(ordered)
        copies = list(decode(blob))
        need(len(copies) == len(ordered))
        digest = sink(number, blob, raw)
        for (idx, payload, caps), sample in zip(ordered, copies, strict=True):
            need(idx == count + 783 and payload == pack(sample))
            need(caps == trial.extremes(sample))
            upper[domains[idx]].append(caps)
            for trace in sample:
                usage[domains[idx]].add(trace)
            exact.update(payload)
            count += 1
        records.append(dict(index=number, cases=len(ordered), private=digest, content=sha(raw)))
        if progress and (number == 0 or count % 80 == 0 or count == len(domains)):
            print("decisions", count, "of", len(domains), flush=True)
    need(count == len(domains) and count > 0)
    summaries = {}
    for name in STEPS:
        ids, frame = panels[name]
        tally = usage[name].summary()
        need(len(ids) == len(upper[name]) and tally["cells"] == len(ids) * 12)
        summaries[name] = dict(limits=trial.bounds(frame, upper[name]), **tally)
    public = dict(endpoints=summaries, drafts=status_tables.drafts(actors))
    manifest = dict(n=count, cells=count * 12, writers=12, chunks=records, content=exact.hexdigest(),
                    agreement=sha(pack(public)), paths=10, conditions=9, comparisons=102)
    return manifest, public


def existing(key):
    frozen = document(sources.FROZEN, key)
    _, spec = sources.available(frozen["support"])
    n = spec["count"]
    need(frozen["n"] == n and frozen["cells"] == n * 12 and frozen["writers"] == 12)
    need(frozen["paths"] == 10 and frozen["conditions"] == 9 and frozen["comparisons"] == 102)
    need(len(frozen["chunks"]) == (n + WIDTH - 1) // WIDTH)
    check = document(PATH, frozen["agreement"])
    need(sum(row["cells"] for row in check["endpoints"].values()) == n * 12)
    need(len(check["drafts"]) == 540)
    need({location(i) for i in range(len(frozen["chunks"]))} == set(folder().iterdir()))
    return frozen


def restore(frozen):
    total, exact = 0, sha256()
    for n, row in enumerate(frozen["chunks"]):
        need(n == row["index"])
        blob = read(location(n), row["private"])
        copies = list(decode(blob))
        need(len(copies) == row["cases"] == min(WIDTH, frozen["n"] - total))
        raw = b"".join(map(pack, copies))
        need(sha(raw) == row["content"])
        exact.update(raw)
        for frames in copies:
            yield 783 + total, frames
            total += 1
    need(exact.hexdigest() == frozen["content"] and total == frozen["n"])


def confirmed(key):
    report = document(sources.CHECKED, key)
    frozen = existing(report["decisions"])
    need(report["identical"] is True)
    need(all(report[k] == frozen[k] for k in ("support", "cells", "content", "agreement")))
    need(sum(1 for _ in restore(frozen)) == frozen["n"])
    return frozen


def compute(key, create):
    if create:
        need(not any(path.exists() for path in (sources.FROZEN, sources.CHECKED, sources.TARGET, sources.RESULTS,
                                                sources.labels("target"), PATH, folder())))
        previous = key
    else:
        previous = existing(key)["support"]
    actors, panels, data = sources.observations(previous)
    if create:
        folder().mkdir(mode=0o700)

    def sink(j, blob, raw):
        if create:
            return put(location(j), blob)
        stored = read(location(j))
        need(b"".join(map(pack, decode(stored))) == raw)
        return sha(stored)

    manifest, public = join(actors, panels, generate(actors, data), sink, True)
    need(len(list(folder().iterdir())) == len(manifest["chunks"]))
    need(put(PATH, pack(public), create) == manifest["agreement"])
    receipt = dict(support=previous, **manifest)
    signature = put(sources.FROZEN, pack(receipt), create)
    if not create:
        need(signature == key)
    print("decisions", manifest["cells"], signature)


def confirm(key, create):
    if create:
        need(not sources.CHECKED.exists() and not sources.TARGET.exists() and not sources.labels("target").exists())
        need(key == sha(read(sources.FROZEN)))
    # Replay the whole sample before sealing. A check of the existing files
    # alone cannot issue a confirmation on a newly computed archive.
    if create:
        compute(key, False)
    frozen = existing(key)
    total = sum(1 for _ in restore(frozen))
    need(total == frozen["n"] and total * 12 == frozen["cells"])
    record = dict(decisions=key, identical=True,
                  **{k: frozen[k] for k in ("support", "cells", "content", "agreement")})
    print("confirmed", total, put(sources.CHECKED, pack(record), create))


def run(args):
    need(len(args) == 2)
    name, key = args
    if name == "--record":
        compute(key, True)
    elif name == "--replay":
        confirm(key, True)
    elif name == "--check":
        confirmed(key)
        confirm(document(sources.CHECKED, key)["decisions"], False)
    else:
        need(name == "--repeat")
        compute(key, False)


if __name__ == "__main__":
    run(sys.argv[1:])
