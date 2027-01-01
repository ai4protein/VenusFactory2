"""Retain each complete journal path and verify its independent numerical reconstruction."""
import json
from pathlib import Path
import zlib

from availability import home, need, pack, put, read, sha
import access_choices as first
import access_recompute as second
from access_inputs import TASKS, panel


def filename(task, i):
    need(task in TASKS and type(i) is int and 0 <= i < 10000)
    return f"{task}-{i:04}.z"


def directory():
    return home() / "blind_choices"


def inspect(path, entry):
    """Only decode an artifact with its recorded size and compressed digest."""
    need(type(entry["bytes"]) is int and 0 < entry["bytes"] < 4_000_000)
    stored = read(path, entry["compressed"])
    stream = zlib.decompressobj()
    raw = stream.decompress(stored, entry["bytes"]+1)
    need(stream.eof and not stream.unused_data and not stream.unconsumed_tail)
    need(len(raw) == entry["bytes"] and sha(raw) == entry["numerical"])
    return raw


def record(directory, task, index, row, references, programs, *, write):
    path = directory/filename(task, index)
    x, known = panel(row)
    facts = first.journal(references[task], x, known, index, programs)
    data = pack(facts)
    if write:
        pin = put(path, zlib.compress(data, level=6))
    else:
        pin = sha(read(path))
    receipt = dict(index=index, bytes=len(data), compressed=pin, numerical=sha(data),
                   rows=len(facts["results"]))
    need(receipt["rows"] == len(programs)*5 and inspect(path, receipt) == data)
    return receipt


def verify(directory, task, index, row, profiles, programs, entry):
    need(entry["index"] == index and entry["rows"] == len(programs)*5)
    replica = second.reconstruct(profiles[task], row["x"], row["known"], index, programs)
    need(pack(replica) == inspect(directory/filename(task, index), entry),
         "different action, reviewer or forecast")
    return entry["numerical"]


def counts(groups, entries, expected=180):
    need(set(groups) == set(entries) == set(TASKS))
    result = {}
    for key, rows in groups.items():
        size = len(rows)
        need(len(entries[key]) == size and size > 0)
        need([r["index"] for r in entries[key]] == list(range(size)))
        need(all(e["rows"] == expected for e in entries[key]))
        result[key] = dict(groups=size, records=size*expected,
                           path=sha(pack([s["numerical"] for s in entries[key]])))
    return result


def closed(directory, groups):
    need(isinstance(directory, Path) and directory.is_absolute() and directory.resolve() == directory)
    wanted = {directory/filename(k, i) for k in TASKS for i in range(len(groups[k]))}
    need(set(directory.iterdir()) == wanted)


def generate(folder, sample, fits, rows, write):
    need(folder.resolve() == folder and not folder.is_symlink())
    if write:
        folder.mkdir(mode=0o700)
    rules = first.library(rows)
    out = {k: [] for k in TASKS}
    groups = sample["tasks"]
    for task, values in groups.items():
        for i, row in enumerate(values):
            note = record(folder, task, i, row, fits, rules, write=write)
            out[task].append(note)
            if (i+1) % 8 == 0 or i+1 == len(values):
                print("decisions", task, i+1, "of", len(values), flush=True)
    closed(folder, groups)
    return out, counts(groups, out)


def replay(folder, sample, rows, entries):
    rules = second.programs(rows)
    groups = sample["tasks"]
    closed(folder, groups)
    result = counts(groups, entries)
    for key, collection in groups.items():
        for i, (row, entry) in enumerate(zip(collection, entries[key], strict=True)):
            verify(folder, key, i, row, sample["references"], rules, entry)
            if (i+1) % 24 == 0 or i+1 == len(collection):
                print("independent replay", key, i+1, "of", len(collection), flush=True)
    return result


def stream(task, sample, entries):
    folder = directory()
    for i, (obs, entry) in enumerate(zip(sample["tasks"][task], entries[task], strict=True)):
        raw = inspect(folder/filename(task, i), entry)
        payload = json.loads(raw)
        need(pack(payload) == raw and payload["index"] == i and len(payload["results"]) == entry["rows"])
        yield obs, payload
