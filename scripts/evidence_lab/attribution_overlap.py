"""Remove early-period article aliases before ranking later-only BioASQ pools."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path

from . import attribution_corpus as corpus


def _aliases(keys):
    return tuple((k, v) for k, v in zip(corpus.FIELDS, keys, strict=True) if v)


def _pools(path, expected, selected):
    """Stream the frozen records without exposing any ranking outcomes."""
    seen = set()
    with gzip.open(path / corpus.RANKINGS, "rt", encoding="utf8") as f:
        for r in map(json.loads, f):
            key = r["question_id"]
            if key in seen or key not in expected or r["provider"] != "elicit":
                raise ValueError("Invalid pool identifier or provider")
            seen.add(key)
            if key not in selected:
                continue
            candidates = r["candidates"]
            if (len(candidates) != corpus.POOL or
                    any(type(x["rank"]) is not int or type(x["year"]) is not int for x in candidates) or
                    sorted(x["rank"] for x in candidates) != list(range(1, corpus.POOL+1))):
                raise ValueError("Invalid ranking or publication year")
            yield key, [(corpus._keys(x), x["year"]) for x in sorted(candidates, key=lambda x: x["rank"])]
    if seen != expected:
        raise ValueError("Missing pools")


def _partition(selected):
    years = defaultdict(set)
    for row in selected.values():
        years[row["family"]].add(row["year"])
    early, late = set(), set()
    for key, row in selected.items():
        group = years[row["family"]]
        if max(group) <= 2018:
            early.add(key)
        elif min(group) > 2018:
            late.add(key)
    return early, late


def _alias_counts(aliases):
    counts = Counter(k for k, _ in aliases)
    return {field: counts[field] for field in corpus.FIELDS}


class _Contacts:
    """Count one article occurrence per role and one per joint match pattern."""

    def __init__(self, references, candidates):
        self.references = references
        self.candidates = candidates
        self.patterns = Counter()
        self.sources = Counter()
        self.touched = set()

    def flag(self, keys):
        aliases = _aliases(keys)
        refs = self.references.intersection(aliases)
        pool = self.candidates.intersection(aliases)
        matched = refs | pool
        if not matched:
            return False
        self.touched.update(matched)
        self.sources["both" if refs and pool else "references" if refs else "candidates"] += 1
        self.patterns["+".join(k for k, v in aliases if (k, v) in matched)] += 1
        return True

    def summary(self):
        return dict(count=self.sources.total(), distinct_aliases=_alias_counts(self.touched),
                    source_interaction={k: self.sources[k] for k in ("references", "candidates", "both")},
                    matched_fields=dict(sorted(self.patterns.items())))


def _evaluate(row, pool):
    if pool:
        orders = corpus._rank(row["query"], [key[2] for key, _ in pool], [y for _, y in pool])
        match = corpus._matcher(row["gold"])
        ids = [match(key) for key, _ in pool]
        hits = [len({ids[i] for i in order[:corpus.BUDGET]} - {None}) for order in orders]
    else:
        hits = [0] * len(corpus.METHODS)
    return dict(family=row["family"], topic=row["topic"], year=row["year"], gold=len(row["gold"]), hits=hits)


def build(path: Path) -> dict:
    expected, selected, original = corpus._inventory(path)
    early, late = _partition(selected)
    if (not early or not late or
            len({selected[k]["family"] for k in early}) != original["early_only"] or
            len({selected[k]["family"] for k in late}) != original["late_only"]):
        raise ValueError("Period partition mismatch")
    references = {a for key in early for g in selected[key]["gold"] for a in _aliases(g)}
    candidates = set()
    pending = {}
    for key, pool in _pools(path, expected, early | late):
        if key in early:
            candidates.update(a for keys, _ in pool for a in _aliases(keys))
        else:
            pending[key] = pool
    if pending.keys() != late:
        raise ValueError("Missing late questions")

    flagged = _Contacts(references, candidates)
    removed = _Contacts(references, candidates)
    affected, flagged_families = set(), set()
    survivors = set()
    available = Counter()
    interaction = Counter()
    rows = []
    for key in sorted(late):
        row = selected[key]
        nflag = sum(flagged.flag(g) for g in row["gold"])
        kept = [(ids, year) for ids, year in pending[key] if not removed.flag(ids)]
        reduced = len(kept) < corpus.POOL
        if nflag:
            flagged_families.add(row["family"])
        if reduced:
            affected.add(row["family"])
        interaction[bool(nflag), reduced] += 1
        available[len(kept)] += 1
        survivors.update(a for ids, _ in kept for a in _aliases(ids))
        rows.append(_evaluate(row, kept))

    residual = (survivors & references) | (survivors & candidates)
    total = corpus.POOL * len(late)
    retained = sum(n * count for n, count in available.items())
    if residual or retained + removed.sources.total() != total:
        raise ValueError("Unreconciled purge")
    meta = dict(
        source=original["source"], sha256=original["sha256"], methods=original["methods"],
        pool=corpus.POOL, budget=corpus.BUDGET, rrf_k=original["rrf_k"],
        early_only=original["early_only"], late_only=original["late_only"], both_periods=original["both_periods"],
        early_questions=len(early), late_questions=len(late), omitted_questions=len(selected)-len(early)-len(late),
        early_aliases=dict(references=_alias_counts(references), candidates=_alias_counts(candidates),
                           both=_alias_counts(references & candidates), union=_alias_counts(references | candidates)),
        later_gold=sum(r["gold"] for r in rows), flagged_gold=flagged.summary(),
        flagged_families=len(flagged_families), affected_families=len(affected),
        question_interaction=dict(neither=interaction[False, False], only_gold=interaction[True, False],
                                  only_pool=interaction[False, True], both=interaction[True, True]),
        initial_candidates=total, removed=removed.summary(), remaining_candidates=retained,
        residual_overlap=_alias_counts(residual), empty_pools=available[0],
        reduced_budget=sum(count for n, count in available.items() if n < corpus.BUDGET),
        available_reads=sum(min(corpus.BUDGET, n)*count for n, count in available.items()),
        remaining_pool_sizes={str(n): count for n, count in sorted(available.items())},
    )
    return dict(meta=meta, rows=sorted(rows, key=lambda row: row["topic"]))


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--build", type=Path, required=True, help="Directory of frozen Elicit source files.")
    print(corpus._save(corpus.BASE / "purged.json", build(p.parse_args().build)))


if __name__ == "__main__":
    main()
