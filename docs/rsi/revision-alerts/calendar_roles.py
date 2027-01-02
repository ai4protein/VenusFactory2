"""Partition the feed records without assigning any outcome on held-out targets."""
from __future__ import annotations

from datetime import date
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import receipts
import schema
import screen
import source as s
from source import require


def parse(data):
    return {k: schema.Initial(field, date.fromisoformat(stamp), title, size, bit)
            for k, (field, stamp, title, size, bit) in data.items()}


def sections(roster):
    assignments = roster["roles"]
    train = set(assignments["fit"]) | set(assignments["bank"])
    for wave in assignments["waves"]:
        train.update(k for k, _ in wave)
    prior = set()
    later = set()
    for batches in assignments["fields"].values():
        for goals, support in batches:
            require(1 <= len(goals) <= 4 and len(support) == 4)
            require(later.isdisjoint(goals) and prior.isdisjoint(support))
            prior.update(support)
            later.update(goals)
    require(all([train, prior, later]))
    require(len(train | prior | later) == len(train)+len(prior)+len(later))
    require(train | prior | later <= set(roster["metadata"]))
    return dict(teaching=train, support=prior, targets=later)


def partition(roster, papers):
    metadata = roster["metadata"]
    buckets = sections(roster)
    def snapshot(keys):
        table = {}
        for k in sorted(keys):
            editions = papers[k]
            require([editions[1][0], editions[1][1].isoformat()] == metadata[k][:2])
            table[k] = [[i, field, day.isoformat()] for i, (field, day, _) in sorted(editions.items())]
        return table
    training = buckets["teaching"]
    local = dict(fit=roster["roles"]["fit"], bank=roster["roles"]["bank"],
                 waves=roster["roles"]["waves"], features={k: metadata[k] for k in sorted(training)},
                 dates=snapshot(training))
    forecasting = dict(groups=roster["roles"]["fields"], dates=snapshot(buckets["support"]),
                       features={k: metadata[k] for k in sorted(buckets["support"] | buckets["targets"])})
    return {"teaching.local": local, "support.local": forecasting, "targets.local": snapshot(buckets["targets"])}


def flag(entries):
    """Called one section at a time, after approval for that section."""
    first, category, day = entries[0]
    require(first == 1 and category in s.SUBJECTS)
    remaining = [i for i, _, _ in entries[1:]]
    require(remaining == sorted(set(remaining)) and all(type(i) is int and i >= 2 for i in remaining))
    start = date.fromisoformat(day)
    previous = start
    for _, c, stamp in entries[1:]:
        end = date.fromisoformat(stamp)
        require(c in s.SUBJECTS and previous <= end)
        previous = end
    present = any(v == 2 and f == category and (date.fromisoformat(t)-start).days <= 180
                  for v, f, t in entries[1:])
    lookup = {v: (f, date.fromisoformat(t).toordinal()) for v, f, t in entries}
    alternate = 2 in lookup and lookup[2][0] == category and lookup[2][1] <= start.toordinal()+180
    require(present == alternate)
    return int(present)


def prepare(folder, eligibility, new):
    s.check_directory(folder)
    approved = s.read(folder/"eligibility.json", eligibility)
    require(approved["allocation"]["sufficient"] is True and not approved["allocation"]["failures"])
    require(approved["source"] == s.sha((folder/"pages/complete.json").read_bytes()))
    roster = s.read(folder/"roster.local", approved["split"])
    for k, digest in approved["methods"].items():
        require(k == Path(k).name and s.sha((s.AREA/k).read_bytes()) == digest)
    initial = parse(roster["metadata"])
    prior, report = schema.allocate(initial)
    require(s.encoded(prior) == s.encoded(roster["roles"]) and report == approved["allocation"])
    papers, links, repeated = screen.frame(folder/"pages")
    bad = {work for work, _ in repeated}
    for component in screen.identity.traverse(links):
        require(not component.intersection(bad) or component.isdisjoint(initial))
    require(len(repeated) == approved["linkage"]["repeated_pairs"])
    require(sum(repeated.values()) == approved["linkage"]["extra_rows"])
    packets = partition(roster, papers)
    summary = dict(eligibility=eligibility, contents={n: s.sha(s.encoded(v)) for n, v in packets.items()})
    for name, obj in {**packets, "partitions.json": summary}.items():
        path = folder/name
        if new:
            receipts.put(path, obj)
        require(s.read(path) == obj)
    return s.sha(s.encoded(summary))


if __name__ == "__main__":
    require(len(sys.argv) == 4 and sys.argv[1] in ("--record", "--check"))
    print(prepare(Path(sys.argv[2]), sys.argv[3], sys.argv[1] == "--record"))
