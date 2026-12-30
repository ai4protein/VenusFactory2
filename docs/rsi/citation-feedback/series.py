"""Freeze the acquisition before requested XML and keep answers outside this entry point."""

from collections import Counter
from contextlib import contextmanager
import json
import sys

from access_xml import inspect
import format_pilot
import open_data
from pairs import PHASES, WIDTH, Pairs, schedule
from projection import DESIGN, ANSWERS, files, save_projection
from screen import load
from transport import HERE, PRIVATE, digest, lines, need, pack, write

LOCK = HERE / "series.lock"
LOGS = [HERE / (p + "_xml.jsonl") for p in PHASES]
OUTPUTS = [HERE / (p + "_pairs.json") for p in PHASES]
CODE = (
    "FORMAT.md",
    "CLOUD.md",
    "COLLECTION.md",
    "SIMILARITY.md",
    "series.py",
    "pairs.py",
    "open_data.py",
    "projection.py",
    "similarity.py",
    "access_xml.py",
    "format_pilot.py",
    "markup.py",
    "transport.py",
    "identity.py",
    "screen.py",
    "inventory.py",
    "screening.json",
    "cloud.lock",
    "cloud.json",
    "cloud.jsonl",
    "format.lock",
    "format.json",
    "format.jsonl",
)


def fingerprints():
    return {n: digest((HERE / n).read_bytes()) for n in CODE}


def freeze():
    need(not any(p.exists() for p in [LOCK, *OUTPUTS, *LOGS, DESIGN, ANSWERS]))
    a = open_data.analyze()
    need(pack(a) == open_data.OUT.read_bytes())
    need(pack(format_pilot.analyze()) == format_pilot.OUT.read_bytes())
    ok = sum(
        0 < q.get("size", 0) <= open_data.LIMIT
        for q in lines(open_data.LOG)
        if q["event"] == "complete"
    )
    need(ok >= 28 and a["all"]["status"]["parsed"] >= 16)
    need(min(a[k]["at_least"]["8"] for k in PHASES) >= 1)
    pool = load()
    need(format_pilot.LOCK.read_bytes() == pack(format_pilot.freeze(format_pilot.select(pool))))
    need(open_data.LOCK.read_bytes() == pack(open_data.lock(open_data.subset(pool))))
    public = schedule(pool).public()
    write(LOCK, dict(code=fingerprints(), plan=public))
    print("available journal components", Counter(g[1] for g in public["groups"]))


@contextmanager
def single_instance():
    lock = PRIVATE / "series-owner"
    need(not lock.is_symlink())
    with lock.open("a+b") as f:
        f.seek(0)
        if sys.platform == "win32":
            import msvcrt

            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def controlled(pairs, p, online):
    records = {
        i: pairs.roster.records[i]
        for phase, group in pairs.roster.groups.values()
        if p == phase
        for i in group
    }
    log = LOGS[p]
    if online:
        need(not OUTPUTS[p].exists())
        reader = open_data.CloudReader(log, records, save_projection)
    else:
        done, _, _, _ = inspect(lines(log))
        need(
            all(
                i in records and r["request"] == digest(open_data.location(records[i]["c"]).encode())
                for i, r in done.items()
            )
        )
    active = set()
    for k in range(WIDTH):
        wave = pairs.wave(p, k)
        if online:
            need(fingerprints() == json.loads(LOCK.read_bytes())["code"])
            need(
                set(reader.done) <= active | set(wave) or set(wave) <= set(reader.done),
                "invalid resume boundary",
            )
            answer = reader.run(wave)
        else:
            answer = [done[i] for i in wave]
        active.update(wave)
        pairs.advance(p, k, answer)
        if online:
            print(PHASES[p], k + 1, len(wave), len(pairs.accepted), flush=True)
    events = lines(log)
    done, _, _, _ = inspect(events)
    need(set(done) == active)
    for i, r in done.items():
        expected = digest(open_data.location(records[i]["c"]).encode())
        need(expected == r["request"])
        left, right = files(records[i])
        if r.get("reason") == "saved":
            need(digest(left.read_bytes()) == r["projection"] and right.is_file())
        else:
            need(not left.exists() and not right.exists())
    info = pairs.result(p)
    labels = {}
    for plan in pairs.accepted.values():
        for pub in pairs.publishers[plan["group"]]:
            if pub:
                labels.setdefault(pub, len(labels))
    for pair in info["membership"]:
        pair["publishers"] = [labels.get(v) for v in pairs.publishers[pair["group"]]]
    result = dict(
        **info,
        events=Counter(e["event"] for e in events),
        ledger=digest(log.read_bytes()),
        lock=digest(LOCK.read_bytes()),
    )
    if online:
        write(OUTPUTS[p], result)
    need(OUTPUTS[p].read_bytes() == pack(result))
    print(
        PHASES[p],
        "units",
        len(info["membership"]),
        "articles",
        info["articles"],
        "paired tests",
        info["pairs"],
        "events",
        result["events"],
        flush=True,
    )
    return result


def collect(through, online=False):
    with single_instance():
        pool = load()
        roster = schedule(pool)
        frozen = dict(code=fingerprints(), plan=roster.public())
        need(LOCK.read_bytes() == pack(frozen))
        for path in (DESIGN, ANSWERS):
            need(path.parent == PRIVATE and not path.is_symlink())
            if online and through == 0:
                path.mkdir(exist_ok=True)
            need(path.is_dir())
        if online and through == 0:
            need(not LOGS[1].exists())
        pairs = Pairs(roster, pool)
        for p in range(through + 1):
            controlled(pairs, p, online and p == through)
        need(LOCK.read_bytes() == pack(dict(code=fingerprints(), plan=roster.public())))
        if through == 1:
            all_files = {
                files(roster.records[e["slot"]])[0].name
                for log in LOGS
                for e in lines(log)
                if e.get("reason") == "saved"
            }
            for path in (DESIGN, ANSWERS):
                need(all_files == {x.name for x in path.iterdir()})
        return pairs


if __name__ == "__main__":
    need(len(sys.argv) == 2)
    op = sys.argv[1]
    if op == "--freeze":
        freeze()
    elif op in ("--collect-early", "--collect-late", "--verify-early", "--verify-late"):
        collect(int(op.endswith("late")), op.startswith("--collect"))
    else:
        raise ValueError("unsupported operation")
