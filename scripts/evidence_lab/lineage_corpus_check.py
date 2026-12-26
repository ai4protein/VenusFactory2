"""Reconstruct the survey and, only when supplied, audit an opened numeric panel.

History assembly and the transport/cache reader are shared with the acquisition.
Selection, alias handling, assignment, ranking and credit calculations here do
not call any primary implementation of those operations.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from heapq import nsmallest
from itertools import chain, combinations
import json
from math import fsum, log1p, sqrt
from pathlib import Path
import re
import unicodedata

from scripts.evidence_lab import lineage_corpus_fetch as transport

YEARS = ("2021", "2020")
COLUMNS = ((1,), tuple(range(5)), (0,), (2,), (3,), (4,), *combinations(range(5), 2))


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _bytes(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode("utf8")


def _text(title):
    norm = unicodedata.normalize("NFKC", title).casefold()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in norm).split())


def _hash(text):
    return sha256(text.encode("utf8")).digest()


def _block(rows):
    pids, names = set(), set()
    for row in rows:
        pid = row["id"].strip()
        if row["source"] == "MED" and re.fullmatch("[0-9]+", pid) and int(pid) > 0:
            pids.add(str(int(pid)))
        name = _text(row["title"])
        if name:
            names.add(_hash(name))
    return pids, names


def _free(pid, title, history, external):
    return (pid not in history[0] and pid not in external[0]
            and _hash(title) not in history[1] and _hash(title) not in external[1])


def _search(year, records, history, other):
    eligible = []
    for row in records:
        pid, title = row["id"], _text(row["title"])
        if (row["source"] == "MED" and re.fullmatch("[1-9][0-9]{0,8}", pid)
                and row["isOpenAccess"] == "Y" and row["hasReferences"] == "Y"
                and row["firstPublicationDate"][:5] == year+"-"
                and re.search(r"\bproteins?\b", title)
                and _free(pid, title, history, other)):
            eligible.append((_hash(f"vf-lineage-review|{year}|{pid}"), title, pid))
    by_title = defaultdict(list)
    for key, title, pid in eligible:
        by_title[title].append((key, pid))
    order = sorted(min(items) for items in by_title.values())
    return [pid for _, pid in order[:600]], len(eligible), len(order)


def _reconstruct(records, seeds, refs, history, opposite):
    queries = {r["id"]: _text(r["title"]) for r in records}
    _check(len(queries) == len(records) and set(seeds) == set(refs)
           and len(seeds) == len(refs), "Invalid source keys")
    review_texts = set(queries.values())
    # Construct the bipartite citation and title relations from all sampled
    # documents first. Neither dropping a review nor a missing title frees an ID.
    names, aliases, cited = defaultdict(set), defaultdict(set), defaultdict(set)
    for owner, articles in refs.items():
        for record in articles:
            pid = record["id"]
            if record["source"] != "MED" or re.fullmatch("[1-9][0-9]*", pid) is None:
                continue
            cited[pid].add(owner)
            title = _text(record["title"])
            if title:
                names[pid].add(title)
                aliases[title].add(pid)

    safe = defaultdict(dict)
    for pid, titles in names.items():
        if len(pid) > 9 or pid in queries or len(cited[pid]) != 1 or len(titles) != 1:
            continue
        owner, = cited[pid]
        title, = titles
        if (len(aliases[title]) == 1 and title not in review_texts
                and _free(pid, title, history, opposite)):
            safe[owner][pid] = title

    eligible = [s for s in seeds if len(safe[s]) >= 30 and _free(s, queries[s], history, opposite)]
    parts, titles, owners, used = [], {}, {}, {}
    for start in range(0, len(eligible)-5, 6):
        reviews = eligible[start:start+6]
        cycle = [[] for _ in range(9)]
        items = []
        for s in reviews:
            used[s] = queries[s]
            items.extend(safe[s])
            titles.update(safe[s])
            owners.update(dict.fromkeys(safe[s], s))
        for index, p in enumerate(sorted(items, key=lambda x: _hash("vf-trial-pool|"+x))):
            cycle[index % 9].append(p)
        for pool in cycle:
            pool.sort(key=lambda x: _hash("vf-trial-tie|"+x))
            _check(len(pool) >= 20, "Short candidate pool")
        parts.append((reviews, cycle))
    return (parts, used, titles, owners), len(eligible)


def _identity(year, docs, seeds, refs, history, opposite, selection, expected, meta):
    search = selection["counts"][year]
    sampled, n, distinct = _search(year, docs, history, opposite[0])
    _check(sampled == seeds and len(seeds) == 600 and search["hits"] == len(docs)
           and search["eligible"] == n and search["unique"] == distinct
           and search["selected"] == len(seeds) and search["ordered_sha256"]
           == sha256(_bytes(seeds)+b"\n").hexdigest(), "Review selection drift")
    found, eligible = _reconstruct(docs, seeds, refs, history, opposite[1])
    _check(found == expected, "Independent citation assignment disagrees")
    groups, queries, titles, owner = found
    pids = set(queries) | set(titles)
    names = set(map(_hash, chain(queries.values(), titles.values())))
    overlaps = {source+"_"+field: len(items & banned)
                for source, block in (("prior", history), ("opposite", opposite[1]))
                for field, items, banned in zip(("id", "title"), (pids, names), block, strict=True)}
    _check(len(pids) == len(names) == len(queries)+len(titles) and not any(overlaps.values()),
           "Non-independent bibliographic records")
    sizes = [len(pool) for _, pools in groups for pool in pools]
    balance = dict(selected=len(seeds), eligible=eligible, queries=len(queries),
                   references=sum(map(len, refs.values())), candidates=len(titles), topics=len(groups),
                   sufficient=len(groups) >= 60,
                   assignment_sha256=sha256(_bytes([groups, owner])).hexdigest(),
                   titles_sha256=sha256(_bytes([queries, titles])).hexdigest(),
                   retained_ids_sha256=sha256(("\n".join(sorted(pids, key=int))+"\n").encode()).hexdigest(),
                   retained_titles_sha256=sha256(b"".join(sorted(names))).hexdigest())
    _check(all(meta[k] == v for k, v in balance.items()) and sum(sizes) == len(titles)
           and sum(meta["removed_reviews"].values()) == len(seeds)-len(queries)
           and sum(meta["removed_references"].values()) == balance["references"]-len(titles),
           "Inconsistent inventory totals")
    return dict(**balance, overlaps=overlaps, pools=len(sizes),
                shortest=min(sizes, default=None), longest=max(sizes, default=None))


def _grams(text):
    return Counter(zip(text, text[1:], text[2:]))


def _basis(query, titles):
    """Build ranks via an independent implementation of the five title similarities."""
    n = len(titles)
    _check(n >= 20, "Incomplete title ranking")
    words, documents = Counter(query.split()), [Counter(t.split()) for t in titles]
    mean = sum(doc.total() for doc in documents) / n or 1.
    freq = Counter(w for doc in documents for w in doc.keys())
    weights = {w:log1p((n + .5 - freq[w]) / (.5 + freq[w])) for w in words.keys() | freq.keys()}
    q = {w:words[w]*weights[w] for w in words}
    qlen = fsum(x**2 for x in q.values())
    grams = _grams(query)
    gsize = sum(x*x for x in grams.values())
    similarities = []
    for label, doc in zip(titles, documents, strict=True):
        shared = words.keys() & doc.keys()
        smoothing = 1.2*(.25+.75*doc.total()/mean)
        bm = fsum(weights[w]*2.2*doc[w]/(doc[w]+smoothing) for w in sorted(shared))
        g = _grams(label)
        gd = sqrt(gsize*sum(x*x for x in g.values()))
        trigram = sum(g[key]*grams[key] for key in g)/gd if gd else 0.
        weighted = {w:doc[w]*weights[w] for w in doc}
        denom = sqrt(qlen*fsum(x**2 for x in weighted.values()))
        tfidf = fsum(q[w]*weighted[w] for w in shared)/denom if denom else 0.
        denominator = len(set(words) | set(doc))
        jac = len(shared)/denominator if denominator else 0.
        similarities.append((bm, len(shared), trigram, tfidf, jac))
    out = []
    for j in range(5):
        ordered = sorted(range(n), key=lambda i: (-similarities[i][j], i))
        inverse = [0]*n
        for rank, i in enumerate(ordered, 1):
            inverse[i] = 1_000_000_000 // (60+rank)
        out.append(inverse)
    return out


def _top(query, titles):
    basis = _basis(query, titles)
    for columns in COLUMNS:
        yield nsmallest(10, range(len(titles)),
                        key=lambda i: (-sum(basis[j][i] for j in columns), i))


def _credit(year, parts, meta, panel):
    _check(type(panel) is dict and panel.keys() == {"meta", "rows"}
           and _bytes(meta) == _bytes(panel["meta"]), "Panel metadata mismatch")
    groups, queries, titles, owner = parts
    rows = panel["rows"]
    _check(type(rows) is list and len(rows) == len(groups) > 0, "Panel group count")
    trace, count = sha256(), 0
    for topic, (members, pools) in enumerate(groups, 1):
        item = rows[topic-1]
        _check(type(item) is dict and item.keys() == {"topic", "reviews"}
               and type(item["topic"]) is int and item["topic"] == topic
               and type(item["reviews"]) is list and len(item["reviews"]) == 6, "Panel topic")
        for i, seed in enumerate(members):
            grid = item["reviews"][i]
            _check(type(grid) is list and len(grid) == 9, "Panel pools")
            for j, pool in enumerate(pools):
                labels = [titles[pid] for pid in pool]
                _check(type(grid[j]) is list and len(grid[j]) == 16, "Panel columns")
                for k, top in enumerate(_top(queries[seed], labels)):
                    winners = [pool[index] for index in top]
                    hits = Counter(owner[pid] for pid in winners)
                    _check(type(grid[j][k]) is int and grid[j][k] == hits[seed]*1000,
                           f"Incorrect credit at {year}/{topic}/{i}/{j}/{k}")
                    trace.update(_bytes([year, topic, i, j, k, winners])+b"\n")
                    count += 1
    _check(count == 864*len(groups), "Numerical audit coverage")
    return dict(scores=count, rows_sha256=sha256(_bytes(rows)).hexdigest(),
                top_ten_sha256=trace.hexdigest())


def _receipt_check(folder):
    """Check chronology including failures, independent of response completion order."""
    raw = (folder/"public"/"requests.jsonl").read_bytes().splitlines()
    events = list(map(json.loads, raw))
    start = json.loads((folder/"public"/"plan.json").read_bytes())
    selection = json.loads((folder/"public"/"selection.json").read_bytes())
    weights = [[int(j in columns) for j in range(5)] for columns in COLUMNS]
    _check(start["policy"]["weights"] == weights, "Column order")
    # A worker records completion time before waiting for the log mutex.
    # Completion timestamps across different workers need not be monotonic.
    # The shared reader checks each response against its own request.
    dates = [e["at"] for e in events if e["phase"] == "request"]
    _check(dates == sorted(dates) and all(
        start["at"] <= e["at"] <= selection["at"] if e["endpoint"] == "search"
        else selection["at"] <= e["at"] for e in events), "Cohort chronology")
    return selection


def verify(folder, panel=None):
    """Recheck the inventory. Numeric credit verification is opt-in via a supplied panel."""
    folder = Path(folder)
    if panel is not None:
        _check(type(panel) is dict and set(panel) == set(YEARS), "Both years required")
    meta, primary, (docs, selected, refs, history) = transport.run(folder, online=False)
    selection = _receipt_check(folder)
    blocks = {y:(_block(docs[y]), _block(chain(docs[y], *refs[y].values()))) for y in YEARS}
    result = {}
    for y, opposite in zip(YEARS, reversed(YEARS), strict=True):
        result[y] = _identity(y, docs[y], selected[y], refs[y], history, blocks[opposite],
                              selection, primary[y], meta[y])
        if panel is not None:
            _check(result[y]["sufficient"], "Insufficient groups for numerical audit")
            result[y]["numerical"] = _credit(y, primary[y], meta[y], panel[y])
    return result


if __name__ == "__main__":
    from scripts.evidence_lab.lineage_corpus_history import ROOT
    print(json.dumps(verify(ROOT), sort_keys=True))
