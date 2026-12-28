"""Fit once before 2001. Persist only rank permutations and article flags."""
from collections import Counter, defaultdict
from io import BytesIO
import json
import math
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from inventory import (HERE, TRAIN, SHA, article_id, audit, digest, get, normalize,
                       pack, records, require, save)

PIN = "17d1f42a5a7df468062bd577e91cfe61e0a355dc2129bb4dea5d70dcd188c703"
FLAGS = "training/drugprot_training_relations.tsv"
ENDS = (2000, 2004, 2006, 2011, 2012, 2015)
STREAMS = 8


def calendar():
    raw = (HERE / "sampling.lock").read_bytes()
    require(digest(raw) == PIN)
    table = json.loads(raw)
    for label, name in [("dates", "calendar.json"), ("counts", "coverage.json"),
                        ("events", "acquisition.jsonl")]:
        require(digest((HERE/name).read_bytes()) == table[label])
    return json.loads((HERE / "calendar.json").read_bytes())


def annotations(archive, rows):
    require(digest(archive) == SHA)
    with ZipFile(BytesIO(archive)) as z:
        # No relation class, mention index or entity name is parsed.
        numbers = [article_id(line.partition(b"\t")[0].decode("ascii"))
                   for line in z.read(FLAGS).splitlines() if line.strip()]
    require(len(numbers) == 17288 and set(numbers) <= {r[0] for r in rows})
    return set(numbers)


def period(year):
    require(1983 <= year <= ENDS[-1])
    return next(i for i, last in enumerate(ENDS) if year <= last)


def balance(dates):
    counts = defaultdict(Counter)
    for item in dates:
        if item and period(item[0]) > 0:
            counts[item[1]][period(item[0])] += 1
    groups = [Counter() for _ in range(STREAMS)]
    assigned = {}
    for key in sorted(counts, key=lambda j: (-counts[j].total(), j)):
        # The quadratic contribution from this journal alone is common.
        def cost(i):
            return sum(n * groups[i][w] for w, n in counts[key].items())
        index = min(range(STREAMS), key=cost)
        groups[index].update(counts[key])
        assigned[key] = index
    return assigned


def partition(rows, dates):
    require(len(rows) == len(dates))
    assigned = balance(dates)
    waves = [[[] for _ in range(STREAMS)] for _ in range(5)]
    foundation = []
    order = [digest(("vf-read-v1/"+row[0]).encode("ascii")) for row in rows]
    require(len(set(order)) == len(order))
    for i, info in enumerate(dates):
        if info is None:
            continue
        year, journal = info
        wave = period(year)
        if wave == 0:
            foundation.append(i)
        else:
            waves[wave-1][assigned[journal]].append(i)
    dropped, pools = [], []
    for wave in waves:
        grouped, unused = [], []
        for indices in wave:
            ids = sorted(indices, key=lambda i: (dates[i][0], order[i]))
            unused.append(len(ids) % 8)
            grouped.append([sorted(ids[j:j+8], key=order.__getitem__)
                            for j in range(0, len(ids)-7, 8)])
        dropped.append(unused)
        pools.append(grouped)
    return sorted(foundation, key=order.__getitem__), pools, dropped


def views(title, body):
    t, b = normalize(title).split(), normalize(body).split()
    name = " ".join(t)
    words = [set(t), set(b), {name[i:i+3] for i in range(len(name)-2)},
             set(zip(b, b[1:]))]
    features = [len(t)//4, len(b)//40, len(set(b))//20, len(words[0] & words[1])//3]
    for text in (title, body):
        length = max(1, len(text))
        features += [sum(c.isdigit() for c in text)*50//length,
                     sum(c.isupper() for c in text)*25//length,
                     text.count("-")*80//length, text.count("(")*100//length]
    words.append(set(enumerate(features)))
    # Namespaces avoid collisions between pairs, shape bins and ordinary words.
    return [tuple(sorted(v)) for v in words]


def fit(examples):
    counts = [Counter(), Counter()]
    n = Counter()
    for parts, y in examples:
        n[y] += 1
        counts[y].update((j, x) for j, group in enumerate(parts) for x in group)
    require(n[0] and n[1])
    vocab = {k: math.log(((counts[1][k]+1)*(n[0]+2))/((counts[0][k]+1)*(n[1]+2)))
             for k, count in (counts[0]+counts[1]).items() if count >= 3}

    def project(parts):
        return [[(j, x) for x in group if (j, x) in vocab] for j, group in enumerate(parts)]

    def flatten(items):
        return [k for group in items for k in group]

    # Six ordered passes over unit-length binary document vectors.
    # Fixed step size 0.5. An empty vector always has zero linear score.
    linear = defaultdict(float)
    dataset = [(flatten(project(x)), y) for x, y in examples]
    for _ in range(6):
        for keys, y in dataset:
            scale = math.sqrt(max(1, len(keys)))
            score = math.fsum(linear[key] for key in keys)/scale
            delta = 0.5*(y - 1/(1+math.exp(-score)))/scale
            for key in keys:
                linear[key] += delta

    def predict(parts):
        groups = project(parts)
        def value(model, keys):
            score = math.fsum(model[k] for k in keys)/math.sqrt(max(1, len(keys)))
            return round(score, 9)
        return [value(vocab, keys) for keys in groups] + [value(linear, flatten(groups))]
    return predict


def rank(values):
    require(len(values) == 8 and all(len(row) == 6 for row in values))
    result = [[] for _ in values]
    for column in zip(*values):
        for place, i in enumerate(sorted(range(8), key=lambda i: -column[i])):
            result[i].append(7-place)
    return result

def materialize(rows, flags, dates):
    base, pools, dropped = partition(rows, dates)
    labels = [int(row[0] in flags) for row in rows]
    score = fit([(views(*rows[i][1:]), labels[i]) for i in base])

    def project(indices):
        matrix = rank([score(views(*rows[i][1:])) for i in indices])
        return [row + [labels[i]] for row, i in zip(matrix, indices, strict=True)]

    paper_counts = Counter(period(day[0]) for day in dates if day)
    totals = [paper_counts[w] for w in range(6)]
    panel = [[[project(pool) for pool in stream] for stream in wave] for wave in pools]
    sizes = [[len(stream) for stream in wave] for wave in panel]
    require(len(base) == totals[0])
    require(all(8*sum(sizes[w])+sum(dropped[w]) == totals[w+1] for w in range(5)))
    incidence = [sum(row[-1] for stream in wave for pool in stream for row in pool)
                 for wave in panel]
    return panel, dict(documents=totals, pools=sizes, dropped=dropped, targets=incidence,
                       initial_targets=sum(labels[i] for i in base),
                       grouping=digest(pack([base, pools])))


def prepare(root):
    dates = calendar()
    root.mkdir()
    log = root/"projection.jsonl"
    record = audit(log)
    step = "fetch"
    try:
        raw = get("training", TRAIN, SHA, record)
        rows = records(raw)
        step = "partition"
        require(len(rows) == len(dates) == 3500)
        step = "index"
        outcomes = annotations(raw, rows)
        step = "numeric"
        panel, flow = materialize(rows, outcomes, dates)
        require(flow["documents"] == [568, 452, 362, 378, 608, 1130])
        lock = dict(sampling=PIN, archive=SHA, events=digest(log.read_bytes()),
                    panel=save(root/"panel.json", panel), flow=save(root/"flow.json", flow))
        print(flow)
        print(save(root/"projection.lock", lock))
    except Exception as exc:
        record(dict(state="incomplete", step=step, kind=type(exc).__name__))
        raise RuntimeError("Projection failed at " + step) from None


if __name__ == "__main__":
    require(len(sys.argv) == 2)
    prepare(Path(sys.argv[1]))
