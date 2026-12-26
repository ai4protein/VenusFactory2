"""Build an aggregate-only, fixed-pool BioASQ article recovery study."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
from itertools import combinations
import json
from math import fsum, log1p, sqrt
from pathlib import Path
import re
import unicodedata

BASE = Path(__file__).resolve().parents[2] / "docs/rsi/attribution-study"
SOURCE = "010b6abc530d9e37d9e1fc3bd115f841395dc494"
QUESTIONS = "bioasq.jsonl"
RANKINGS = "elicit_results.jsonl.gz"
HASHES = {
    QUESTIONS: "7031ed7d91f6bb07147d1e212914b1eba7a6c7ff8b975741d4e263bac1c1aa69",
    RANKINGS: "5710792f4afef89d2bd89d16afe9efb52954c42ce7ce1b62f320f1abd2858795",
    "manifest.json": "a4087747bd1c4ff9ece1003c7634952d0d674717f92a8e8a03123e87671d1714",
}
N = 5486
POOL = 200
BUDGET = 20
METHODS = ("original", "bm25", "coverage", "trigram", "recency",
           "bm25_rrf", "coverage_rrf", "trigram_rrf", "recency_rrf")
SCREEN = re.compile(
    r"\b(?:proteins?|polypeptides?|peptides?|enzymes?|receptors?|kinases?|antibod(?:y|ies)|"
    r"immunoglobulins?|ubiquitins?|collagens?|proteases?|histones?|phosphatases?|polymerases?|"
    r"ligases?|transferases?|cytokines?|chemokines?|interleukins?|caspases?|integrins?|"
    r"globulins?|albumins?|hemoglobins?|haemoglobins?)\b"
)
WORDS = re.compile(r"[^\W_]+")
FIELDS = ("pmid", "doi", "title")


def _normal(value):
    return " ".join(WORDS.findall(unicodedata.normalize("NFKC", value or "").casefold()))


def _keys(record):
    pmid = (record["pmid"] or "").strip()
    url = re.fullmatch(r"https?://pubmed\.ncbi\.nlm\.nih\.gov/([0-9]+)/?", pmid, re.I)
    if url:
        pmid = url[1]
    if pmid and (not re.fullmatch("[0-9]+", pmid) or int(pmid) <= 0):
        raise ValueError("Invalid publication identifier")
    doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "",
                 (record["doi"] or "").strip().casefold())
    return (str(int(pmid)) if pmid else "", doi, _normal(record["title"]))


def _gold(records):
    """A gold PMID is the unit of credit. Reject duplicate or absent IDs."""
    rows = [_keys(r) for r in records]
    if not rows or any(not p for p, _, _ in rows) or len({r[0] for r in rows}) != len(rows):
        raise ValueError("Missing or duplicate gold PMID")
    return rows


def _matcher(gold):
    maps = [defaultdict(set) for _ in FIELDS]
    for i, keys in enumerate(gold):
        for index, value in zip(maps, keys, strict=True):
            if value:
                index[value].add(i)

    def match(keys):
        for index, value in zip(maps, keys, strict=True):
            if not value or value not in index:
                continue
            choices = index[value]
            if len(choices) != 1:
                return None
            i, = choices
            # A DOI or title cannot override contradictory persistent IDs.
            if any(a and b and a != b for a, b in zip(gold[i][:2], keys[:2], strict=True)):
                return None
            return i
        return None

    return match


def _name(kind, key):
    return kind + sha256((kind + "|" + key).encode()).hexdigest()[:16]


def _questions(records):
    """Link on the complete input so out-of-screen questions can bridge families."""
    parents = {}
    owner = {}
    selected = {}
    years = Counter()

    def root(node):
        while node != parents[node]:
            parents[node] = parents[parents[node]]
            node = parents[node]
        return node

    for r in records:
        key = r["question_id"]
        if not key or key in parents:
            raise ValueError("Duplicate or blank question key")
        parents[key] = key
        q = _normal(r["question"])
        gold = _gold(r["gold"])
        if not q or type(r["max_year"]) is not int or r["max_year"] != r["bioasq_year"]:
            raise ValueError("Invalid question metadata")
        links = [("query", q)] + [(k, v) for g in gold for k, v in zip(FIELDS, g, strict=True) if v]
        for link in links:
            a, b = root(key), root(owner.setdefault(link, key))
            parents[max(a, b)] = min(a, b)
        if SCREEN.search(q):
            selected[key] = dict(query=q, year=r["max_year"], gold=gold, topic=_name("T", key))
            years[r["max_year"]] += 1

    families = defaultdict(set)
    for key, row in selected.items():
        row["family"] = _name("F", root(key))
        families[row["family"]].add(row["year"])
    if (len(families) != len({root(k) for k in selected}) or
            len({row["topic"] for row in selected.values()}) != len(selected)):
        raise ValueError("Truncated digest collision")
    sizes = Counter(row["family"] for row in selected.values())
    meta = dict(questions=len(parents), retained=len(selected), excluded=len(parents)-len(selected),
                by_year={str(y): n for y, n in sorted(years.items())}, families=len(families),
                multiyear=sum(len(value) > 1 for value in families.values()),
                early_only=sum(max(value) <= 2018 for value in families.values()),
                late_only=sum(min(value) > 2018 for value in families.values()),
                both_periods=sum(min(value) <= 2018 < max(value) for value in families.values()),
                largest=sorted(sizes.values(), reverse=True)[:10],
                screen=SCREEN.pattern, grouping="Full graph of normalized questions and gold PMID, DOI or title")
    return parents.keys(), selected, meta


def _grams(s):
    return Counter(s[i:i+3] for i in range(len(s)-2))


def _order(values):
    return sorted(range(len(values)), key=values.__getitem__, reverse=True)


def _fusion(order):
    # Original order is the input index. Calculate each rational score in one division.
    scores = [0.] * len(order)
    for position, i in enumerate(order, 1):
        a, b = 60 + i + 1, 60 + position
        scores[i] = (a + b) / (a * b)
    return _order(scores)


def _rank(query, titles, years):
    """Only the question text, candidate titles, years and input ranks are visible."""
    n = len(titles)
    if n == 0 or len(years) != n:
        raise ValueError("Incomplete pool")
    words = sorted(set(query.split()))
    grams = _grams(query)
    norm = sum(x*x for x in grams.values())
    tokens = [s.split() for s in titles]
    mean = sum(map(len, tokens)) / n or 1.
    freq = Counter(t for doc in tokens for t in set(doc))
    idf = {t: log1p((n - freq[t] + .5)/(freq[t] + .5)) for t in words}
    bm, coverage, trigram = [], [], []
    for title, doc in zip(titles, tokens, strict=True):
        counts = Counter(doc)
        penalty = 1.2 * (.25 + .75 * len(doc)/mean)
        matched = [t for t in words if t in counts]
        bm.append(fsum(idf[t]*2.2*counts[t]/(counts[t]+penalty) for t in matched))
        coverage.append(len(matched))
        g = _grams(title)
        denom = norm * sum(x*x for x in g.values())
        trigram.append(sum(g[t]*v for t, v in grams.items())/sqrt(denom) if denom else 0.)
    ordered = [_order(values) for values in (bm, coverage, trigram, years)]
    return [list(range(n)), *ordered, *map(_fusion, ordered)]


def _score(row, candidates, overlap):
    if (len(candidates) != POOL or
            any(type(x["rank"]) is not int or type(x["year"]) is not int for x in candidates) or
            sorted(x["rank"] for x in candidates) != list(range(1, POOL+1))):
        raise ValueError("Invalid pool, rankings or years")
    ordered = sorted(candidates, key=lambda x: x["rank"])
    keys = [_keys(r) for r in ordered]
    ranks = _rank(row["query"], [k[2] for k in keys], [r["year"] for r in ordered])
    gold_aliases = {(k, v) for g in row["gold"] for k, v in zip(FIELDS, g, strict=True) if v}
    for article in keys:
        aliases = [(k, v) for k, v in zip(FIELDS, article, strict=True) if v]
        gold_alias = any(a in gold_aliases for a in aliases)
        record = (row["family"], row["topic"], row["year"] <= 2018, gold_alias)
        for kind, value in aliases:
            overlap[kind][value].add(record)
    match = _matcher(row["gold"])
    credits = [match(k) for k in keys]
    hits = [len({credits[i] for i in ranking[:BUDGET]} - {None}) for ranking in ranks]
    return dict(family=row["family"], topic=row["topic"], year=row["year"], gold=len(row["gold"]), hits=hits)


def _overlap(columns):
    result = {}
    for kind, index in columns.items():
        shared, questions, families = [], set(), set()
        cross = 0
        for entries in index.values():
            if len(entries) < 2:
                continue
            group = {r[0] for r in entries}
            if len(group) < 2:
                continue
            shared.append(group)
            # Retain only records with no local gold alias and a different family
            # containing the same identifier in the opposite time period.
            early = {f for f, _, before, gold in entries if before and not gold}
            late = {f for f, _, before, gold in entries if not before and not gold}
            if early and late and len(early | late) >= 2:
                cross += 1
                for family, topic, before, gold in entries:
                    if not gold and ((late if before else early) - {family}):
                        questions.add(topic)
                        families.add(family)
        result[kind] = dict(distinct=len(index), shared=len(shared),
                            affected=len(set().union(*shared)),
                            family_pairs=len({pair for s in shared for pair in combinations(sorted(s), 2)}),
                            cross_period_unlabelled=dict(aliases=cross, questions=len(questions),
                                                         families=len(families)))
    return result


def _inventory(path):
    for name, expected in HASHES.items():
        if sha256((path / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Source digest mismatch for {name}")
    with (path / QUESTIONS).open(encoding="utf8") as f:
        all_keys, selected, meta = _questions(map(json.loads, f))
    if len(all_keys) != N or not selected:
        raise ValueError("Unexpected question cohort")
    meta.update(source=SOURCE, sha256=HASHES, methods=list(METHODS), pool=POOL, budget=BUDGET, rrf_k=60)
    return all_keys, selected, meta


def build(path: Path) -> dict:
    """Score all retained questions, including empty-hit pools, in topic hash order."""
    all_keys, selected, meta = _inventory(path)
    seen, rows = set(), []
    overlap = {k: defaultdict(set) for k in FIELDS}
    with gzip.open(path / RANKINGS, "rt", encoding="utf8") as f:
        for r in map(json.loads, f):
            key = r["question_id"]
            if key in seen or key not in all_keys or r["provider"] != "elicit":
                raise ValueError("Invalid ranking key or provider")
            seen.add(key)
            if key in selected:
                rows.append(_score(selected[key], r["candidates"], overlap))
    if seen != all_keys:
        raise ValueError("Missing ranking records")
    meta.update(candidate_overlap=_overlap(overlap), candidate_rows=POOL*len(rows))
    return dict(meta=meta, rows=sorted(rows, key=lambda r: r["topic"]))


def _save(path, data):
    raw = (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    try:
        with path.open("xb") as out:
            out.write(raw)
    except FileExistsError:
        if path.read_bytes().replace(b"\r\n", b"\n") != raw:
            raise ValueError("Archived cohort mismatch") from None
    return sha256(raw).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--open", type=Path, help="Compute or validate the immutable cohort.")
    modes.add_argument("--inventory", type=Path, help="Count questions and families without scoring.")
    args = p.parse_args()
    if args.inventory:
        print(json.dumps(_inventory(args.inventory)[2], sort_keys=True))
    else:
        print(_save(BASE / "cohort.json", build(args.open)))


if __name__ == "__main__":
    main()
