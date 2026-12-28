"""Outcome-blind matching and deterministic assignment before unmasking counts."""
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / "archive-coverage"
sys.path.insert(0, str(ARCHIVE))
import library
import intake
from access import need

SIZE = (4, 6)
LIMIT = 128


def allocate(pool, *, pivot="2025-06-01"):
    rows = defaultdict(list)
    for outlet, records in pool.items():
        for item in records:
            rows[int(item[0] >= pivot), outlet].append(item)
    candidates = defaultdict(set)
    first, shared = {}, defaultdict(set)
    for key, values in rows.items():
        if len(values) < 12:
            continue
        masked = [(*v[:3], 0) for v in values]
        result = intake.extract(masked)
        if result is None:
            continue
        candidates[key[0]].add(key)
        for pair in result[1]:
            other = first.setdefault(pair, key)
            if other != key:
                shared[pair].update((other, key))
    rivals = defaultdict(set)
    for members in shared.values():
        for key in members:
            rivals[key].update(m for m in members if m[1] != key[1])

    def rank(key):
        p, outlet = key
        return ((1-p, outlet) in candidates[1-p], len(rivals[key]),
                intake.tag("stability-pick-v1", str(p), *outlet))

    counts = [len(candidates[p]) for p in range(2)]
    queues = [sorted(candidates[p], key=rank, reverse=True) for p in range(2)]
    selected = [[], []]
    removed = [dict(selected=0, reused=0, shared=0) for p in range(2)]
    n = 0
    for i in range(LIMIT):
        remaining = list(SIZE)
        while sum(remaining):
            p = min((k for k in range(2) if remaining[k]),
                    key=lambda k: (Fraction(len(candidates[k]), remaining[k]), k))
            if not candidates[p]:
                break
            while queues[p][-1] not in candidates[p]:
                queues[p].pop()
            key = queues[p].pop()
            selected[p].append(key)
            remaining[p] -= 1
            for side, other in rivals[key] | {(0, key[1]), (1, key[1])}:
                if (side,other) in candidates[side]:
                    reason = ("selected" if key == (side,other) else
                              "reused" if key[1] == other else "shared")
                    removed[side][reason] += 1
                    candidates[side].remove((side,other))
        if sum(remaining):
            break
        n += 1

    for p, keys in enumerate(selected):
        del keys[n*SIZE[p]:]
        keys.sort(key=lambda k: intake.tag("stability-role-v1", str(p), *k[1]))
    tasks = ["title", "access"] if n >= 64 else ["title"] if n >= 32 else []
    per = n // len(tasks) if tasks else 0
    stats = dict(candidates=counts, complete=n, tasks=tasks, groups_per_task=per,
                 unused=n-per*len(tasks))
    for p, record in enumerate(removed):
        record["remaining"] = len(candidates[p])
        need(sum(record.values()) == counts[p])
    stats["allocation_counts"] = removed
    result = {task: [] for task in tasks}
    outlets, signatures = set(), set()
    for i in range(per*len(tasks)):
        label = i % len(tasks)
        group = {}
        for p, name in enumerate(("support", "targets")):
            size = SIZE[p]
            group[name] = []
            for key in selected[p][i*size:(i+1)*size]:
                values = [(*v[:3], v[3][label]) for v in rows[key]]
                counts, pairs = intake.extract(values)
                need(key[1] not in outlets and not pairs.intersection(signatures))
                outlets.add(key[1])
                signatures.update(pairs)
                group[name].append(counts)
            need(len(group[name]) == size)
        result[tasks[label]].append(group)
    stats.update(outlets=len(outlets), distinct_pairs=len(signatures))
    return result, stats
