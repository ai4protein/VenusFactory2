"""Synthetic bibliographic metadata only. Never open the locked evaluation inputs."""
from collections import defaultdict
import gzip
from hashlib import sha256
import json

import pytest

from scripts.evidence_lab import attribution_corpus as corpus


def article(number, title="", **kw):
    return dict(pmid=str(number) if number else None, title=title, doi=kw.get("doi"))


def question(key, query, *articles, year=2017):
    return dict(question_id=key, question=query, bioasq_year=year, max_year=year, gold=articles)


def test_bridges_use_complete_input_and_repeats_ignore_punctuation():
    rows = [
        question("a", "Peptide-A?", article(1)),
        question("b", "peptide a", article(2, "ABC")),
        question("c", "other", article(3, "Abc."), article(10, doi="10.5/XYZ")),
        question("d", "HISTONES!", article(4, doi="https://doi.org/10.5/xyz"), year=2021),
        question("z", "ANTIBODIES", article(88)),
        question("h", "nonprotein", article(20)),
        question("e", "Collagen", article(1)),
    ]
    keys, selected, meta = corpus._questions(rows)
    assert len(keys) == 7 and set(selected) == set("abdez")
    assert len({selected[k]["family"] for k in "abde"}) == 1
    assert meta["families"] == 2 and meta["both_periods"] == 1
    assert meta["early_only"] == 1 and meta["late_only"] == 0
    assert selected == corpus._questions(reversed(rows))[1]


def test_persistent_identifiers_override_ambiguous_titles():
    match = corpus._matcher(corpus._gold([
        article(1, "ABC", doi="10.5/p"), article(2, "abc"), article(3, "XYZ", doi="10.5/q")
    ]))
    assert match(corpus._keys(article(1))) == 0
    assert match(corpus._keys(article("https://pubmed.ncbi.nlm.nih.gov/01/"))) == 0
    with pytest.raises(ValueError):
        corpus._keys(article("https://invalid.example/1"))
    assert match(corpus._keys(article(0, doi="DOI:10.5/P"))) == 0
    assert match(corpus._keys(article(0, "Xyz."))) == 2
    assert match(corpus._keys(article(0, "abc"))) is None
    assert match(corpus._keys(article(1, doi="10.5/q"))) is None
    assert match(corpus._keys(article(30, "xyz", doi="10.5/q"))) is None
    assert match(corpus._keys(article(0, "xyz", doi="10.5/no"))) is None


@pytest.mark.parametrize("gold", [[], [article(0)], [article(12), article("012")]])
def test_require_one_or_more_unique_gold_pmids(gold):
    with pytest.raises(ValueError):
        corpus._gold(gold)


def test_ties_and_fusion_order():
    tied = corpus._rank("empty", [""] * 5, [2001] * 5)
    assert tied == [list(range(5))] * 9
    assert corpus._fusion([1, 0, 2]) == [0, 1, 2]
    ranks = corpus._rank("cat dog dog", ["cat", "dog", "cat dog", "cat cat"], [2009, 2012, 2005, 2020])
    assert ranks[0] == [0, 1, 2, 3]
    assert ranks[1][0] == 2 and ranks[2] == [2, 0, 1, 3]
    assert ranks[3][0] == 2 and ranks[4] == [3, 1, 0, 2]
    assert ranks[5:] == [corpus._fusion(order) for order in ranks[1:5]]


def test_cross_period_candidate_diagnostics_require_unlabelled_in_both_families():
    samples = {"pmid": {
        "1": {("A", "a1", True, False), ("A", "a2", False, False), ("B", "b", False, False)},
        "2": {("A", "a1", True, True), ("B", "b", False, False)},
        "3": {("A", "a1", True, False), ("A", "a2", False, False)},
    }}
    result = corpus._overlap(samples)["pmid"]
    assert result["family_pairs"] == 1 and result["shared"] == 2
    assert result["cross_period_unlabelled"] == dict(aliases=1, questions=2, families=2)


def pool():
    return [dict(article(i, "other"), rank=i, year=2020) for i in range(1, 201)]


def test_rank_keys_fail_closed():
    records = pool()
    records[1]["rank"] = 1
    with pytest.raises(ValueError, match="Invalid pool"):
        corpus._score({}, records, defaultdict(set))


def test_synthetic_end_to_end_null_trials_and_overlap(tmp_path, monkeypatch):
    monkeypatch.setattr(corpus, "N", 2)
    questions = [question("x", "protein", article(1), article(100)), question("y", "kinase", article(201))]
    docs = pool()
    docs[1]["pmid"] = "1"
    docs[99]["title"] = "protein"
    rankings = [dict(question_id=k, provider="elicit", candidates=docs[::-1]) for k in "xy"]
    (tmp_path / corpus.QUESTIONS).write_text("\n".join(map(json.dumps, questions)), encoding="utf8")
    with gzip.open(tmp_path / corpus.RANKINGS, "wt", encoding="utf8") as f:
        f.write("\n".join(map(json.dumps, rankings)))
    monkeypatch.setattr(corpus, "HASHES", {p.name: sha256(p.read_bytes()).hexdigest() for p in tmp_path.iterdir()})
    result = corpus.build(tmp_path)
    assert len(result["rows"]) == 2
    missed, scored = sorted(result["rows"], key=lambda x: x["gold"])
    assert missed["hits"] == [0]*9
    assert scored["hits"][:5] == [1, 2, 2, 2, 1]
    assert set(scored) == {"topic", "family", "year", "gold", "hits"}
    assert "other" not in json.dumps(result)
    path = tmp_path / "out.json"
    digest = corpus._save(path, result)
    assert digest == corpus._save(path, corpus.build(tmp_path))
    with pytest.raises(ValueError, match="Archived cohort mismatch"):
        corpus._save(path, {})
    assert sha256(path.read_bytes()).hexdigest() == digest
    (tmp_path / corpus.QUESTIONS).write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest"):
        corpus.build(tmp_path)
