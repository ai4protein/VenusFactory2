"""Commit all terminal forecasts, not just the winning option's probability."""
from collections import Counter
from hashlib import sha256
import json
import os

import editions as e
from editions import need
import terminal_paths as main
import verify_terminal as peer


def check_keys(rows):
    a = main.histories(rows)
    b = peer.registry(rows)
    need(a == b)
    return a,b


def receipt(public):
    programs = [(r["case"],r["rule"]) for r in public]
    counts = Counter(r["status"] for r in public)
    need(sum(counts.values()) == 180 and set(counts) <= {"valid","invalid_expression"})
    return dict(records=len(programs),status=dict(counts),formulas=e.sha(e.pack(programs)))


def stream(path):
    need(path.resolve() == path and path.is_file())
    with path.open("rb") as f:
        for line in f:
            need(line.endswith(b"\n") and len(line) <= 1024*1024)
            value = json.loads(line)
            need(e.pack(value) == line,"noncanonical prediction record")
            yield value,line


def add(counter, projection):
    entries = projection["programs"]
    counter["targets"] += 1
    counter["histories"] += len(entries)
    for result in entries.values():
        counter["forecasts"] += len(result["forecasts"])
        counter["trajectories"] += len(result["traces"])
        for path in result["traces"].values():
            need(len(path) == 4)
            counter["decisions"] += len(path)
            counter["available"] += sum(sum(arm is not None for arm in choice[4]) for choice in path)


def expected(counts, n):
    need(counts["targets"] == n and counts["histories"] == 180*n)
    need(counts["trajectories"] == (9*180+2*12)*n)
    need(counts["forecasts"] == (11*180+2*12)*n)
    need(counts["decisions"] == 4*counts["trajectories"])
    need(counts["decisions"] <= counts["available"] <= 3*counts["decisions"])


def summarize(n,public,counts,digest,length):
    expected(counts,n)
    return dict(counts=dict(counts),bytes=length,sha256=digest.hexdigest(),writing=receipt(public))


def create(path, episodes, public):
    """Save only after both implementations agree for that manuscript."""
    need(path.is_absolute() and path.resolve() == path and not path.is_symlink())
    need(not path.is_relative_to(e.ROOT) and episodes)
    primary,secondary = check_keys(public)
    digest,counts,size = sha256(),Counter(),0
    with path.open("xb") as handle:
        for j,episode in enumerate(episodes):
            obj = main.project(j,episode,primary)
            peer.confirm(j,episode,secondary,obj)
            raw = e.pack(obj)
            need(len(raw) <= 1024*1024 and handle.write(raw) == len(raw))
            digest.update(raw)
            size += len(raw)
            add(counts,obj)
        handle.flush()
        os.fsync(handle.fileno())
    need(size == path.stat().st_size)
    return summarize(len(episodes),public,counts,digest,size)


def replay(path, episodes, public, commitment):
    secondary = peer.registry(public)
    digest,counts,size = sha256(),Counter(),0
    for j,(episode,(obj,line)) in enumerate(zip(episodes,stream(path),strict=True)):
        peer.confirm(j,episode,secondary,obj)
        add(counts,obj)
        digest.update(line)
        size += len(line)
    actual = summarize(len(episodes),public,counts,digest,size)
    need(actual == commitment,"prior commitment differs")
    return actual
