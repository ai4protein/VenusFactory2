"""Separate journals before inspecting any human annotation values."""
from collections import defaultdict
import argparse
import json

from census import CACHE, YEARS, require, source
from records import key, digest

SIZE = 24
DEV = 60
TEST = ("test11", "test16")
FOLDS = ("train", "dev", *TEST)


def group(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["journal"]].append(r)
    return groups


def allocation(years):
    journals = {y: group(rows) for y, rows in years.items()}
    usable = {y: {j for j, rows in bank.items() if len(rows) >= SIZE}
              for y, bank in journals.items()}
    both = usable[2011] & usable[2016]
    older = usable[2011] - both
    newer = usable[2016] - both
    # Take a uniform subset of the eligible older journals for development.
    dev = set(sorted(usable[2011],key=lambda j:key("vf-primary-development|"+j))[:DEV])
    require(len(dev) == DEV, "too few development journals")
    first, second = older - dev, set(newer)
    for j in sorted(both-dev, key=lambda j:key("vf-primary-year|"+j)):
        (first if len(first) < len(second) else second).add(j)
    training = set(journals[2011]) - (usable[2011] | usable[2016])
    train = [r for r in years[2011] if r["journal"] in training]
    folds = {"train": train}
    for label, y, journal_ids in zip(("dev", *TEST),(2011,2011,2016),(dev,first,second)):
        folds[label] = []
        for j in sorted(journal_ids,key=lambda j:key("vf-primary-journal|"+j)):
            items = sorted(journals[y][j],key=lambda r:key("vf-primary-publication|"+r["id"]))
            folds[label].extend(items[:len(items)//SIZE*SIZE])
    return folds


def signature(folds):
    outputs = {}
    journals, papers, names, dois, learned = (set() for _ in range(5))
    for label in FOLDS:
        rows = folds[label]
        by_j = group(rows)
        topics = {h[0] for r in rows for h in r["topics"]}
        specific = {h[0] for r in rows for h in r["topics"] if h[-1]}
        require(not journals.intersection(by_j), "journal overlap")
        journals.update(by_j)
        for row in rows:
            require(row["id"] not in papers and row["title"] not in names
                    and not dois.intersection(row["doi"]),"publication overlap")
            papers.add(row["id"])
            names.add(row["title"])
            dois.update(row["doi"])
        if label != "train":
            require(all(len(block)%SIZE==0 for block in by_j.values()), "journal block")
        out = dict(n=len(rows), journals=len(by_j), largest=max(map(len, by_j.values()),default=0),
                   headings=len(topics), protein=len(specific), positions=sum(len(r["topics"]) for r in rows),
                   records=digest(source.encoded(rows)))
        if label in TEST:
            out.update(heading_overlap=len(topics & learned), exclusive_protein=len(specific-learned),
                       positions_unseen=sum(h[0] not in learned for r in rows for h in r["topics"]),
                       papers_unseen_protein=sum(any(h[-1] and h[0] not in learned for h in r["topics"])
                                                 for r in rows))
        else:
            learned.update(topics)
        outputs[label] = out
    return outputs


def load_inputs():
    inv = source.read(CACHE/"inventory.json")
    years = {}
    for y in YEARS:
        path = CACHE/f"{y}-eligible.json"
        require(digest(path.read_bytes()) == inv["years"][str(y)]["eligible"], "eligibility changed")
        years[y] = source.read(path)
    return years


def isolate(folds):
    """Mechanical routing only. Never calculate a class count here."""
    routes = defaultdict(list)
    targets = {}
    for fold, rows in folds.items():
        targets[fold] = [None]*len(rows)
        for idx, row in enumerate(rows):
            name, offset = row["index"]
            routes[name].append((fold, idx, offset))
    for y in YEARS:
        for name, sha in source.read(CACHE/f"{y}-pages.json").items():
            rc = CACHE/"receipts"/name
            require(digest(rc.read_bytes()) == sha, "receipt changed")
            receipt = source.read(rc)
            xs, ys = [(CACHE/p/name).read_bytes() for p in ("inputs", "sealed")]
            require(digest(xs) == receipt["inputs"] and digest(ys) == receipt["sealed"], "page changed")
            a, b = json.loads(xs), json.loads(ys)
            require(len(a) == len(b) and digest(source.encoded([a,b])) == receipt["projected"],
                    "broken numerical binding")
            for fold, idx, offset in routes.get(name, []):
                row = folds[fold][idx]
                require(dict(a[offset],index=[name,offset]) == row
                        and len(b[offset]) == len(row["topics"]), "label binding")
                targets[fold][idx] = b[offset]
    checks = {}
    for fold, rows in targets.items():
        require(None not in rows, "incomplete route")
        raw = source.encoded(rows)
        source.save(CACHE/f"{fold}-outcomes.json",raw)
        checks[fold] = digest(raw)
    return checks


def run(partition):
    folds = allocation(load_inputs())
    report = signature(folds)
    source.save(CACHE/"roster.json", source.encoded(report))
    if partition:
        require(all(report[k]["journals"] >= 40 for k in TEST)
                and len(folds["train"]) >= 2500, "Insufficient independent venues or training")
        source.save(CACHE/"routing.json", source.encoded(isolate(folds)))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--partition", action="store_true")
    run(p.parse_args().partition)
