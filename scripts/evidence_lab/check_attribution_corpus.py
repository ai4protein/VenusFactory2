"""Audit the frozen article recovery counts directly from three local sources.

This stand-alone reconstruction does not import the builder or inspect any
model responses. Its only outputs are numbers of checks and disagreements.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import gzip
from hashlib import sha256
from itertools import combinations
import json
from math import fsum, log
from pathlib import Path
import re
from unicodedata import normalize


ARCHIVE = Path(__file__).resolve().parents[2] / "docs/rsi/attribution-study/cohort.json"
DIGESTS = {
    "bioasq.jsonl": "7031ed7d91f6bb07147d1e212914b1eba7a6c7ff8b975741d4e263bac1c1aa69",
    "elicit_results.jsonl.gz": "5710792f4afef89d2bd89d16afe9efb52954c42ce7ce1b62f320f1abd2858795",
    "manifest.json": "a4087747bd1c4ff9ece1003c7634952d0d674717f92a8e8a03123e87671d1714",
}
NAMES = ("pmid", "doi", "title")
SINGULAR = """protein polypeptide peptide enzyme receptor kinase immunoglobulin
ubiquitin collagen protease histone phosphatase polymerase ligase transferase
cytokine chemokine interleukin caspase integrin globulin albumin hemoglobin
haemoglobin""".split()
TERMS = set(SINGULAR) | {s+"s" for s in SINGULAR} | {"antibody", "antibodies"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def normalize_text(s):
    folded = normalize("NFKC", s or "").casefold()
    return re.sub(r"[\W_]+", " ", folded).strip()


def document(record):
    pid = (record["pmid"] or "").strip()
    if pid:
        pid = re.sub(r"^https?://pubmed\.ncbi\.nlm\.nih\.gov/([0-9]+)/?$", r"\1", pid, flags=re.I)
        require(pid.isascii() and pid.isdecimal() and int(pid) > 0, "Invalid PMID")
        pid = str(int(pid))
    doi = (record["doi"] or "").strip().casefold()
    for prefix in ("doi:", "https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/"):
        if doi.startswith(prefix):
            doi = doi[len(prefix):].lstrip() if prefix == "doi:" else doi[len(prefix):]
            break
    return pid, doi, normalize_text(record["title"])


def matching_pmid(candidate, references):
    """Check directly against each reference at each identifier tier."""
    for i, value in enumerate(candidate):
        if value:
            possibilities = [ref for ref in references if ref[i] == value]
            if possibilities:
                if len(possibilities) != 1:
                    return None
                best = possibilities[0]
                for j in (0, 1):
                    if candidate[j] and best[j] and candidate[j] != best[j]:
                        return None
                return best[0]
    return None


def opaque(tag, key):
    return tag + sha256(f"{tag}|{key}".encode()).hexdigest()[:16]


def inventory(records):
    # Build an undirected star for every repeated alias. Walk components before
    # applying the inclusion screen so non-retained questions can bridge others.
    neighbors, first, retained = {}, {}, {}
    for row in records:
        q = row["question_id"]
        require(q and q not in neighbors, "Missing or repeated question")
        neighbors[q] = set()
        text = normalize_text(row["question"])
        year = row["bioasq_year"]
        require(text and type(year) is int and year == row["max_year"], "Invalid question metadata")
        refs = list(map(document, row["gold"]))
        pids = {d[0] for d in refs}
        require(refs and "" not in pids and len(pids) == len(refs), "Invalid gold list")
        aliases = {(j, v) for d in refs for j, v in enumerate(d) if v}
        aliases.add((-1, text))
        for alias in aliases:
            old = first.setdefault(alias, q)
            if old != q:
                neighbors[q].add(old)
                neighbors[old].add(q)
        if TERMS.intersection(text.split()):
            retained[q] = dict(text=text, refs=refs, year=year, topic=opaque("T", q))
    visited = set()
    for start in sorted(neighbors):
        if start in visited:
            continue
        stack = [start]
        while stack:
            q = stack.pop()
            if q not in visited:
                visited.add(q)
                stack.extend(neighbors[q] - visited)
                if q in retained:
                    retained[q]["family"] = opaque("F", start)
    return set(neighbors), retained


def grams(s):
    return Counter(zip(s, s[1:], s[2:]))


def orders(query, titles, years):
    """Use integer length factors for BM25 and exact orderings for cosine and RRF."""
    n = len(titles)
    query_words = set(query.split())
    query_grams = grams(query)
    tokens = [t.split() for t in titles]
    lengths = list(map(len, tokens))
    total = sum(lengths) or n
    freq = [Counter(t) for t in tokens]
    idf = {t: log((n+1) / (.5 + sum(t in f for f in freq))) for t in query_words}

    def bm25(i):
        # 2.2 tf / (tf + 0.3 + 0.9 length / mean length)
        terms = []
        for t in query_words.intersection(freq[i]):
            tf = freq[i][t]
            terms.append(idf[t] * (22*tf*total) / ((10*tf+3)*total + 9*n*lengths[i]))
        return fsum(terms)

    def similarity(i):
        target = grams(titles[i])
        dot = sum(v * query_grams[t] for t, v in target.items())
        # Ordering by squared cosine drops the query norm, common to all titles.
        return Fraction(dot*dot, sum(v*v for v in target.values()) or 1)

    def ranked(metric):
        return sorted(range(n), key=lambda i: (-metric(i), i))

    rankings = [ranked(bm25), ranked(lambda i: len(freq[i].keys() & query_words)),
                ranked(similarity), ranked(years.__getitem__)]
    fusions = []
    for ids in rankings:
        scores = {i: Fraction(1, 61+i) + Fraction(1, 60+r) for r, i in enumerate(ids, 1)}
        fusions.append(ranked(scores.__getitem__))
    return [list(range(n)), *rankings, *fusions]


def recover(question, pool, index):
    require(len(pool) == 200 and all(type(p["year"]) is int and type(p["rank"]) is int for p in pool),
            "Invalid pool")
    by_rank = {p["rank"]: p for p in pool}
    require(set(by_rank) == set(range(1, 201)), "Missing or duplicate position")
    candidates = [by_rank[r] for r in range(1, 201)]
    articles = list(map(document, candidates))
    refs = question["refs"]
    credit = [matching_pmid(d, refs) for d in articles]
    rankings = orders(question["text"], [d[2] for d in articles], [p["year"] for p in candidates])
    counts = [len({credit[k] for k in ranking[:20] if credit[k]}) for ranking in rankings]
    row = {k: question[k] for k in ("topic", "family", "year")}
    for article in articles:
        labelled = any(value and any(d[k] == value for d in refs) for k, value in enumerate(article))
        for name, value in zip(NAMES, article, strict=True):
            if value:
                index[name][value].add((row["family"], row["topic"], row["year"] <= 2018, labelled))
    return dict(row, gold=len(refs), hits=counts)


def overlap(aliases):
    shared, crossed = 0, 0
    affected, pairs, topics, groups = set(), set(), set(), set()
    for appearances in aliases.values():
        families = {item[0] for item in appearances}
        if len(families) < 2:
            continue
        shared += 1
        affected.update(families)
        pairs.update(combinations(sorted(families), 2))
        eligible = [(f, t, early) for f, t, early, gold in appearances if not gold]
        participating = [(f, t) for f, t, early in eligible
                         if any(g != f and before != early for g, _, before in eligible)]
        if participating:
            crossed += 1
            topics.update(t for _, t in participating)
            groups.update(f for f, _ in participating)
    return dict(distinct=len(aliases), shared=shared, affected=len(affected), family_pairs=len(pairs),
                cross_period_unlabelled=dict(aliases=crossed, questions=len(topics), families=len(groups)))

def rebuild(raw):
    for name, expected in DIGESTS.items():
        require(sha256((raw/name).read_bytes()).hexdigest() == expected, "Source hash mismatch")
    with (raw/"bioasq.jsonl").open(encoding="utf8") as handle:
        todo, selected = inventory(map(json.loads, handle))
    n = len(todo)
    require(n == 5486 and len(selected) == 673, "Unexpected screening coverage")
    index = {name: defaultdict(set) for name in NAMES}
    rows = []
    with gzip.open(raw/"elicit_results.jsonl.gz", "rt", encoding="utf8") as handle:
        for ranking in map(json.loads, handle):
            q = ranking["question_id"]
            require(q in todo and ranking["provider"] == "elicit", "Invalid or repeated ranking")
            todo.remove(q)
            if q in selected:
                rows.append(recover(selected[q], ranking["candidates"], index))
    require(not todo, "Missing ranking")
    years = defaultdict(list)
    for r in rows:
        years[r["family"]].append(r["year"])
    periods = Counter((min(v) <= 2018, max(v) > 2018) for v in years.values())
    meta = dict(questions=n, retained=len(rows), excluded=n-len(rows),
                by_year=dict(Counter(str(r["year"]) for r in rows)),
                families=len(years), multiyear=sum(len(set(v)) > 1 for v in years.values()),
                early_only=periods[True, False], late_only=periods[False, True],
                both_periods=periods[True, True], largest=sorted(map(len, years.values()), reverse=True)[:10],
                candidate_overlap={key: overlap(v) for key, v in index.items()},
                candidate_rows=200*len(rows), pool=200, budget=20, rrf_k=60, sha256=DIGESTS,
                methods=["original", "bm25", "coverage", "trigram", "recency",
                         "bm25_rrf", "coverage_rrf", "trigram_rrf", "recency_rrf"],
                source="010b6abc530d9e37d9e1fc3bd115f841395dc494")
    return dict(rows=sorted(rows, key=lambda r: r["topic"]), meta=meta)


def compare(rebuilt, archive):
    # Metadata descriptions are free text. Check all numerical fields, methods
    # and provenance. Verify actual eligibility via the topic identifiers.
    require(set(archive) == {"rows", "meta"}, "Invalid cohort structure")
    meta = {k: v for k, v in archive["meta"].items() if k not in ("screen", "grouping")}
    require(json.dumps(meta, sort_keys=True) == json.dumps(rebuilt["meta"], sort_keys=True),
            "Cohort metadata disagreement")
    require(len(archive["rows"]) == len(rebuilt["rows"]), "Question coverage disagreement")
    disagreements = Counter()
    for row, saved in zip(rebuilt["rows"], archive["rows"], strict=True):
        require(set(saved) == set(row) and type(saved["hits"]) is list and len(saved["hits"]) == 9,
                "Invalid row structure")
        for key in ("topic", "family", "year", "gold"):
            if type(saved[key]) != type(row[key]) or row[key] != saved[key]:
                disagreements[key] += 1
        for a, b in zip(row["hits"], saved["hits"], strict=True):
            if type(b) is not int or a != b:
                disagreements["counts"] += 1
    require(not disagreements, "Disagreements: " + json.dumps(dict(disagreements), sort_keys=True))
    return dict(questions_checked=len(rebuilt["rows"]), families_checked=meta["families"],
                counts_checked=9*len(rebuilt["rows"]), disagreements=0)


def verify(raw, cohort=ARCHIVE):
    data = rebuild(raw)
    return compare(data, json.loads(cohort.read_bytes()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("--cohort", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    print(json.dumps(verify(args.raw, args.cohort), sort_keys=True))
