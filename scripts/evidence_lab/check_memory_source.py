"""Cross-check both memory panels from raw archives and cached metadata.

Read local files only, after both numerical panels exist. Never print article
identifiers, titles, individual ratings or individual ranking differences.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from math import fsum, log1p, sqrt
from pathlib import Path
import re

# Independent audit of the previous BioASQ study. No builder or trial imports.
from . import check_attribution_corpus as earlier

BASE = Path(__file__).resolve().parents[2] / "docs/rsi/decision-memory"
METHODS = ["bm25", "coverage", "trigram", "tfidf", "jaccard"]
ARCHIVE = "1c592f487af7e0b5ca3113a1ea8f49662135efd90cbd3b28da5712f4b351986a"
EXCLUSIONS = "9f9ac56307074d537dbd9b450debe9915295d39afd8b304e83caa81eb54e88a8"
require = earlier.require


def digest(text):
    return sha256(text.encode("utf8")).hexdigest()


def _unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "Duplicate field")
    return data


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=_unique)


def equals(actual, expected):
    """Protect the distinction between JSON numbers, booleans and strings."""
    def stable(obj):
        return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return stable(actual) == stable(expected)


def positions(query, titles):
    """Reconstruct each of five scores locally and invert the resulting orders.

    Keep binary64 normalization and final cosine divisions. Substitution of
    an exact squared cosine can change which float comparisons are tied.
    """
    n = len(titles)
    require(n > 0, "Empty candidate list")
    strings = [query, *titles]
    words = [Counter(t.split()) for t in strings]
    doc_sizes = [len(t.split()) for t in titles]
    average = sum(doc_sizes)/n or 1.
    frequencies = Counter(t for doc in words[1:] for t in doc)
    inverse = [log1p((2*n+1-2*d)/(2*d+1)) for d in range(n+1)]

    def weighted(doc):
        return {t: count*inverse[frequencies[t]] for t, count in doc.items()}

    def cosine(left, right):
        norm_left = fsum(v**2 for v in left.values())
        norm_right = fsum(v**2 for v in right.values())
        if not (norm_left and norm_right):
            return 0.
        return fsum(w*left[t] for t, w in right.items() if t in left)/sqrt(norm_left*norm_right)

    tf_query = weighted(words[0])
    grams = earlier.grams(query)
    scores = [[] for _ in METHODS]
    for i, title in enumerate(titles):
        doc = words[i+1]
        shared = set(doc).intersection(words[0])
        adjustment = (.25 + .75*doc_sizes[i]/average)*1.2
        scores[0].append(fsum((2.2*inverse[frequencies[t]])*doc[t]/(adjustment+doc[t]) for t in shared))
        scores[1].append(len(shared))
        scores[2].append(cosine(grams, earlier.grams(title)))
        scores[3].append(cosine(tf_query, weighted(doc)))
        scores[4].append(Fraction(len(shared), len(set(doc).union(words[0])) or 1))
    rows = [[] for _ in titles]
    for col in scores:
        for place, i in enumerate(sorted(range(n), key=lambda j: (-col[j], j)), 1):
            rows[i].append(place)
    return rows


def bio_row(question, candidates):
    keys = [x["rank"] for x in candidates]
    require(len(keys) == 200 and all(type(v) == int for v in keys)
            and set(keys) == set(range(1, 201)), "Invalid provider positions")
    by_rank = {r["rank"]: earlier.document(r) for r in candidates}
    order = sorted(by_rank, key=lambda rank: digest(f"vf-dev|{question['topic']}|{rank}"))
    matrix = positions(question["text"], [by_rank[r][2] for r in order])
    gold = question["refs"]
    reference_index = {g[0]: i for i, g in enumerate(gold, 1)}
    first_ten = set()
    for rank, row in zip(order, matrix, strict=True):
        pid = earlier.matching_pmid(by_rank[rank], gold)
        row.append(reference_index.get(pid, 0))
        if pid and rank <= 10:
            first_ten.add(pid)
    return dict(topic=question["topic"], family=question["family"], items=matrix, provider_hits=len(first_ten))


def development(path):
    for name, fingerprint in earlier.DIGESTS.items():
        require(sha256((path/name).read_bytes()).hexdigest() == fingerprint, "BioASQ source changed")
    with (path/"bioasq.jsonl").open(encoding="utf8") as f:
        expected, retained = earlier.inventory(map(json.loads, f))
    require(len(expected) == 5486 and len(retained) == 673, "Historical sample changed")
    rows = []
    with gzip.open(path/"elicit_results.jsonl.gz", "rt", encoding="utf8") as f:
        for q in map(json.loads, f):
            key = q["question_id"]
            require(key in expected and q["provider"] == "elicit", "Unexpected ranking")
            expected.remove(key)
            if key in retained:
                rows.append(bio_row(retained[key], q["candidates"]))
    require(not expected and len({r["family"] for r in rows}) == 570, "Incomplete development coverage")
    return dict(methods=METHODS, source=earlier.DIGESTS, rows=sorted(rows, key=lambda r: r["topic"]))


def compare(actual, saved):
    """Count mismatched rank/label cells per column without exposing individual results."""
    require(set(actual) == set(saved), "Panel keys differ")
    for key in set(actual) - {"rows"}:
        require(equals(actual[key], saved[key]), f"Changed panel {key}")
    require(len(actual["rows"]) == len(saved["rows"]), "Changed record count")
    mismatches = Counter()
    candidates = 0
    names = METHODS + (["graded", "strict"] if "meta" in actual else ["reference"])
    for a, b in zip(actual["rows"], saved["rows"], strict=True):
        require(set(a) == set(b) and all(equals(a[k], b[k]) for k in a if k != "items"),
                "Changed grouping or reference counts")
        require(len(a["items"]) == len(b["items"]), "Changed candidate positions")
        candidates += len(a["items"])
        for left, right in zip(a["items"], b["items"], strict=True):
            for metric, val, raw in zip(names, left, right, strict=True):
                if type(raw) != int or raw != val:
                    mismatches[metric] += 1
    require(not mismatches, "Differences by column " + str(dict(mismatches)))
    return dict(questions=len(actual["rows"]), families=len({r["family"] for r in actual["rows"]}),
                candidates=candidates, ranks=candidates*len(METHODS), labels=candidates*(len(names)-len(METHODS)),
                disagreements=0)


def _canonical(value):
    token = str(value)
    if type(value) not in (int, str) or not re.fullmatch("[0-9]+", token) or not int(token):
        return None
    return str(int(token))


def aliases(articles, pools):
    """Traverse a bipartite graph of titles/identifiers and retained seeds."""
    index, pointers = defaultdict(set), {}
    for seed, pool in pools.items():
        pointers[seed] = {(kind, token) for item in [seed, *pool] for kind, token in
                          [("publication", item), ("text", articles[item])]}
        for link in pointers[seed]:
            index[link].add(seed)
    labels = {}
    for start in sorted(pools):
        if start in labels:
            continue
        frontier = {start}
        while frontier:
            seed = frontier.pop()
            if seed not in labels:
                labels[seed] = digest("vf-group|" + start)
                for link in pointers[seed]:
                    frontier.update(index.pop(link, set()))
    return labels


def _pages(cache, identifiers):
    ordered = sorted(set(identifiers))
    result = {}
    for start in range(0, len(ordered), 150):
        expected = ordered[start:start+150]
        page = read(cache/"metadata"/(digest(",".join(expected))+".json"))
        require(page["requested"] == expected and set(page["titles"]) <= set(expected),
                "Incorrect title page")
        for key, title in page["titles"].items():
            require(type(title) is str, "Non-string title")
            result[key] = earlier.normalize_text(title)
    return result


def _protein(title):
    return bool(set(title.split()) & earlier.TERMS)


def _screen_pattern():
    words = [word+"s?" for word in earlier.SINGULAR]
    words.insert(words.index("immunoglobulins?"), "antibod(?:y|ies)")
    return r"\b(?:" + "|".join(words) + r")\b"


def _exclusion_set(ids, manifest):
    entries = manifest["excluded"]
    require(EXCLUSIONS == digest("".join(h+"\n" for h in entries)), "Exclusion manifest mismatch")
    targets = set(entries)
    skip = {pid for pid in ids if digest(pid) in targets}
    require(len(skip) == len(entries), "Excluded records absent from archive")
    return skip


def _pool(response, losses):
    values = [_canonical(x) for items in response.values() for x in items]
    losses["invalid"] += values.count(None)
    distinct = set(values) - {None}
    losses["repeated"] += len(values) - len(distinct) - values.count(None)
    return distinct


def _aggregate(votes):
    # Count votes first and round exactly once, with halves to the nearest even.
    def scale(total):
        quotient, remainder = divmod(total, len(votes))
        up = 2*remainder > len(votes) or 2*remainder == len(votes) and quotient % 2
        return quotient + int(up)
    require(votes and all(n in (0, 1, 2) for n in votes), "Incorrect rating")
    return [scale(5000*sum(votes)), scale(10000*votes.count(2))]


def _votes(response):
    ratings = defaultdict(set)
    for value, band in enumerate(("irrelevant", "partial", "relevant")):
        for raw in response[band]:
            pid = _canonical(raw)
            if pid is not None:
                ratings[pid].add(value)
    require(all(len(vals) == 1 for vals in ratings.values()), "Conflicting labels on one record")
    return {pid: next(iter(vals)) for pid, vals in ratings.items()}


def expert_panel(records, titles, skip):
    """Titles are normalized locally by the independent page reader."""
    grouped = defaultdict(list)
    for r in records:
        seed = r["pmid"]
        require(_canonical(seed) and _canonical(seed) == seed, "Invalid seed PMID")
        grouped[seed].append(r["response"])
    selected = {item for item in grouped if _protein(titles.get(item, ""))}
    no_title = sum(not titles.get(x) for x in grouped)
    losses = Counter({key: 0 for key in
                      ("repeated", "invalid", "earlier", "no_title", "outside_intersection", "small_pool", "self_match")})
    pools = {}
    for seed in selected - skip:
        counts = Counter(item for reply in grouped[seed] for item in _pool(reply, losses))
        ok = []
        for pid, n in counts.items():
            if n != len(grouped[seed]):
                losses["outside_intersection"] += 1
            elif pid == seed:
                losses["self_match"] += 1
            elif pid in skip:
                losses["earlier"] += 1
            elif not titles.get(pid):
                losses["no_title"] += 1
            else:
                ok.append(pid)
        if len(ok) >= 20:
            pools[seed] = sorted(ok, key=lambda key: digest("vf-rel|"+seed+"|"+key))
        else:
            losses["small_pool"] += len(ok)
    require(pools, "No expert panel after filtering")
    family = aliases(titles, pools)
    sizes = Counter(family.values())
    stats = dict(archive_sha256=ARCHIVE, exclusion_sha256=EXCLUSIONS,
                 annotations=len(records), seeds=len(grouped), no_title=no_title,
                 not_protein=len(grouped)-len(selected)-no_title, screened=len(selected),
                 earlier_seeds=len(selected & skip), below_minimum=len(selected - skip)-len(pools),
                 candidate_removals=dict(losses), minimum=20,
                 topics=len(pools), families=len(sizes), largest=sorted(sizes.values(), reverse=True)[:10],
                 candidates=sum(map(len, pools.values())), retained_responses=sum(len(grouped[k]) for k in pools),
                 repeated_seeds=sum(len(grouped[k]) > 1 for k in pools),
                 pool_sizes=dict(Counter(str(len(p)) for p in pools.values())), methods=METHODS,
                 screen=_screen_pattern(),
                 titles_sha256=digest(json.dumps(titles, ensure_ascii=False, sort_keys=True, separators=(",", ":"))))
    output = []
    for seed, pool in pools.items():
        matrix = positions(titles[seed], [titles[pid] for pid in pool])
        ballots = [_votes(reply) for reply in grouped[seed]]
        for i, pid in enumerate(pool):
            matrix[i].extend(_aggregate([v[pid] for v in ballots]))
        output.append(dict(topic=digest("vf-topic|"+seed), family=family[seed],
                           annotators=len(ballots), items=matrix))
    return dict(meta=stats, rows=sorted(output, key=lambda q: q["topic"]))


def transfer(path, exclusion):
    source = (path/"RELISH_v1.json.gz").read_bytes()
    require(sha256(source).hexdigest() == ARCHIVE, "Changed expert archive")
    records = json.loads(gzip.decompress(source), object_pairs_hook=_unique)
    raw_ids, seeds = set(), set()
    for record in records:
        response = record["response"]
        require(set(response) == {"partial", "irrelevant", "relevant"} and
                sum(map(len, response.values())) == 60, "Malformed response")
        seeds.add(record["pmid"])
        raw_ids.update(str(i) for group in response.values() for i in group)
    identifiers = {_canonical(x) for x in raw_ids | seeds}
    require(None not in identifiers, "Invalid public article identifier")
    skip = _exclusion_set(identifiers, read(exclusion))
    titles = _pages(path, seeds)
    needed = {str(pid) for r in records if _protein(titles.get(r["pmid"], ""))
              for group in r["response"].values() for pid in group}
    titles.update(_pages(path, needed - seeds))
    return expert_panel(records, titles, skip)


def verify(bioasq, relish, base=BASE):
    recorded = read(base/"transfer.json")
    require(equals(recorded["meta"], read(base/"inventory.json")), "Pre-score coverage changed")
    first = compare(development(bioasq), read(base/"development.json"))
    second = compare(transfer(relish, base/"exclusions.json"), recorded)
    return dict(development=first, transfer=second)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bioasq", type=Path)
    parser.add_argument("relish", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.bioasq, args.relish), sort_keys=True))
