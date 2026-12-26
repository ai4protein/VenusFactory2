"""Reconstruct the sealed numerical panel without using the passage builder.

Run in the repository alongside the archived snapshots. Only normalization
and the five component ranking functions come from earlier studies. Never
write article text, questions, labels or individual document identifiers.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

W = Path(__file__).resolve().parents[2]
HERE = W.parent / "passage-validation"
PRE = HERE.parent / "expert-validation"
ARCHIVE = W / "docs/rsi/passage-transfer"
from scripts.evidence_lab.attribution_corpus import _normal
from scripts.evidence_lab.relish_corpus import ranks

FILES = {
    "train": ("data_2006_trec2006.raw.relevance.tsv.txt", "data_2006_topics_2006topics.txt"),
    "test": ("data_2007_trecgen2007.all.judgments.tsv.txt", "data_2007_2007topics.txt"),
}
POSITIVES = {"train": {b"DEFINITELY", b"POSSIBLY"}, "test": {b"RELEVANT"}}
PINS = {
    "plan.json": "4c3e08e8669ac4541ef96cd0c6dce03277ab6b5e55d727e172524dc45bce76b9",
    "inventory.json": "49274368436c059b403c23e81450ff6d24eba2aac928525904d71424b504fd75",
    "panel.json": "2aa22a7111f93a3cba1262630ed4b93827e2cdbb1d2efc659aa41fc47a15aae3",
}
METHODS = [(1,), tuple(range(5)), (0,), (2,), (3,), (4,), *combinations(range(5), 2)]


def require(test, stage):
    if not test:
        raise RuntimeError(stage)


def digest(data):
    return sha256(json.dumps(data, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":")).encode()).hexdigest()


def pinned(path, checksum):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == checksum, "source checksum")
    return data


def history(meta):
    expected = meta["sha256"]
    used, names = set(), set()
    for name in ("exclusions", "identifiers", "records"):
        raw = (PRE / (name+".json")).read_bytes()
        require(sha256(raw.rstrip()).hexdigest() == expected[name], "history checksum")
        obj = json.loads(raw)
        if name == "exclusions":
            used.update(obj["ids"])
            names.update(obj["titles"])
        elif name == "identifiers":
            annual = set(obj)
            used.update(annual)
        else:
            seen = set()
            for f, check in obj["pages"].items():
                for row in json.loads(pinned(PRE / "records" / f, check)):
                    require(row["id"] not in seen, "annual unique")
                    seen.add(row["id"])
                    names.add(_normal(row["title"]))
            require(annual == seen and len(seen) == obj["total"], "annual coverage")
    names.discard("")
    require(len(used) == meta["ids"] and len(names) == meta["titles"]
            and digest(sorted(used)) == expected["union"], "history coverage")
    return used, names


def queries(data):
    try:
        data = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        data = data.decode("cp1252")
    result = {}
    for row in data.splitlines():
        if not row.strip() or row.strip().startswith("#"):
            continue
        k, _, text = row.partition(">")
        require(k.startswith("<") and k[1:].isdecimal() and _normal(text), "question format")
        q = int(k[1:])
        require(q not in result, "question collision")
        result[q] = _normal(text)
    return result


def collect(split, inv, old, earlier):
    judgments, topics = FILES[split]
    info = inv[split]
    raw = pinned(HERE / judgments, inv["source_sha256"][judgments])
    prompts = queries(pinned(HERE / topics, inv["source_sha256"][topics]))
    owners, positive = defaultdict(set), Counter()
    occurrences = Counter()
    for line in raw.splitlines():
        if not line.strip() or line.lstrip().startswith(b"#"):
            continue
        fields = line.split()
        require(len(fields) == (6 if split == "train" else 5), "assessment columns")
        q, p = int(fields[0]), str(int(fields[1]))
        require(q in prompts and int(p) > 0, "source key")
        owners[p].add(q)
        occurrences[q, p] += 1
        if fields[-1] in POSITIVES[split]:
            positive[q, p] += 1
    require((len(owners), len(occurrences), sum(occurrences.values())) ==
            (info["distinct_ids"], info["pairs"], info["spans"]), "source totals")
    sieve = Counter()
    eligible = {q: [] for q in prompts}
    for p, qs in owners.items():
        if p in old:
            sieve["history"] += len(qs)
        elif p in earlier:
            sieve["previous_year"] += len(qs)
        elif len(qs) > 1:
            sieve["shared"] += len(qs)
        else:
            eligible[next(iter(qs))].append(p)
    require(digest({q:sorted(group) for q,group in eligible.items()}) == info["roster_sha256"]
            and sum(map(len, eligible.values())) == info["requested"], "eligible IDs")
    return eligible, prompts, positive, occurrences, sieve, set(owners)


def load_titles(wanted, inv):
    pages = json.loads((HERE / "pages.json").read_bytes())
    require(digest(pages) == inv["pages_sha256"], "title manifest")
    order = sorted(wanted, key=int)
    require(len(pages) == (len(order)+149)//150, "title page count")
    data = {}
    for i, f in enumerate(sorted(pages)):
        page = json.loads(pinned(HERE / "titles" / f, pages[f]))
        require(f == f"{i:04d}.json" and set(page) <= set(order[150*i:150*(i+1)]),
                "title page coverage")
        data.update({p:_normal(title) for p,title in page.items()})
    require(digest(data) == inv["titles_sha256"], "normalized titles")
    return data


def assign(eligible, names, titles, sieve, info):
    multiplicity = Counter(titles.values())
    retained = {}
    for q, group in sorted(eligible.items()):
        valid = []
        for p in group:
            t = titles.get(p)
            if not t:
                sieve["missing"] += 1
            elif t in names:
                sieve["prior_title"] += 1
            elif multiplicity[t] != 1:
                sieve["alias"] += 1
            else:
                valid.append(p)
        buckets = [[] for _ in range(9)]
        valid.sort(key=lambda p: sha256(b"vf-span-pool|" + p.encode()).hexdigest())
        for i, p in enumerate(valid):
            buckets[i % 9].append(p)
        require(list(map(len, buckets)) == info["pool_sizes"][str(q)], "pool sizes")
        if len(valid) < 108:
            sieve["small_pool"] += len(valid)
            continue
        for pool in buckets:
            pool.sort(key=lambda p:sha256(b"vf-span-tie|" + p.encode()).hexdigest())
        retained[q] = buckets
    require(sieve == Counter(info["removed"]) and list(retained) == info["retained_topics"],
            "exclusion flow")
    return retained


def score_pool(query, candidates, titles, positive):
    rank = ranks(query, [titles[p] for p in candidates])
    require(len(rank) == 5 and all(sorted(r) == list(range(1, len(candidates)+1)) for r in rank),
            "component ranks")
    scores = []
    for selected in METHODS:
        ordering = []
        for i in range(len(candidates)):
            fusion = sum(divmod(1_000_000_000, 60+rank[j][i])[0] for j in selected)
            ordering.append((-fusion, i))
        correct = sum(candidates[i] in positive for _, i in sorted(ordering)[:10])
        scores.append(correct*1000)
    return scores


def verify():
    receipt = json.loads((ARCHIVE / "evaluation.json").read_bytes())
    require(all(receipt[k] == v for k, v in PINS.items()), "receipt")
    pinned(ARCHIVE / "plan.json", PINS["plan.json"])
    inv = json.loads(pinned(ARCHIVE / "inventory.json", PINS["inventory.json"]))
    require(inv["weights"] == [[int(k in m) for k in range(5)] for m in METHODS],
            "method order")
    old, prior_names = history(inv["history"])
    samples, seen, wanted = {}, set(), set()
    for split in FILES:
        row = collect(split, inv, old, seen)
        samples[split] = row
        seen.update(row[-1])
        requested = {p for group in row[0].values() for p in group}
        require(not (requested & wanted), "cross-year overlap")
        wanted.update(requested)
    titles = load_titles(wanted, inv)
    new, constructed, report = {}, {}, {}
    for split, (eligible, prompts, positive, counts, sieve, _) in samples.items():
        assignment = assign(eligible, prior_names, titles, sieve, inv[split])
        constructed[split] = assignment
        new[split] = []
        documents, hits, mixed, no_hits = 0, 0, 0, 0
        for topic, pools in assignment.items():
            docs = {p for pool in pools for p in pool}
            documents += len(docs)
            hit = {p for p in docs if positive[topic,p] > 0}
            hits += len(hit)
            mixed += sum(positive[topic,p] < counts[topic,p] for p in hit)
            no_hits += not hit
            scores = [score_pool(prompts[topic], pool, titles, hit) for pool in pools]
            new[split].append(dict(topic=topic, pools=scores))
        require(documents == inv[split]["candidates"], "retained documents")
        report[split] = dict(assessment_rows=sum(counts.values()), topic_document_pairs=len(counts),
                             positive_rows=sum(positive.values()), positive_pairs=len(positive),
                             retained_documents=documents, retained_positive=hits, mixed_documents=mixed,
                             empty_positive_topics=no_hits, topics=len(assignment), pools=len(assignment)*9)
    require(digest(constructed) == inv["assignment_sha256"], "assignment checksum")
    # Only compare once both years have been constructed independently.
    archive = json.loads(pinned(ARCHIVE / "panel.json", PINS["panel.json"]))
    require(archive["meta"] == inv, "panel metadata")
    for split in FILES:
        differences = []
        for a,b in zip(new[split], archive[split], strict=True):
            require(a["topic"] == b["topic"], "topic order")
            for one,two in zip(a["pools"], b["pools"], strict=True):
                for x,y in zip(one, two, strict=True):
                    require(type(y) is int and 0 <= y <= 10000 and y % 1000 == 0, "score units")
                    differences.append(abs(x-y))
        report[split].update(cells=len(differences), mismatched=sum(x!=0 for x in differences),
                             max_abs_error_bp=max(differences))
    checked = sum(row["cells"] for row in report.values())
    mismatch = sum(row["mismatched"] for row in report.values())
    require(checked == 63*9*16, "cell count")
    return dict(check="independent-document-aggregation-pooling-fusion-precision-at-ten",
                reused=["historical normalization", "five component rank functions"],
                checkpoints=PINS, assignment_sha256=inv["assignment_sha256"],
                script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                history=len(old), requested=len(wanted), aggregates=report,
                cells=checked, mismatches=mismatch, verified=mismatch==0)


if __name__ == "__main__":
    try:
        summary = verify()
    except Exception as exc:
        summary = dict(verified=False, error=type(exc).__name__,
                       stage=str(exc) if type(exc) is RuntimeError else "unexpected input")
    line = json.dumps(summary, sort_keys=True, separators=(",", ":"))
    print(line)
    raise SystemExit(0 if summary["verified"] else 1)
