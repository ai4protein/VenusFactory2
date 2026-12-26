"""Small synthetic inputs only. No network, archived answers or actual cohort."""
from collections import defaultdict
from copy import deepcopy
import unittest

from scripts.evidence_lab import check_attribution_corpus as audit


def article(pid, doi="", title=""):
    return dict(pmid=pid, doi=doi, title=title)


def question(key, text, *papers):
    return dict(question_id=key, question=text, gold=list(papers), max_year=2015, bioasq_year=2015)


class IndependentCorpusTests(unittest.TestCase):
    def test_transitive_linkage_and_lexical_screen(self):
        rows = [question("z", "A peptide", article("1")),
                question("a", "Unselected", article("1"), article("2", "doi:REf")),
                question("m", "Antibodies", article("3", "https://doi.org/ref")),
                question("b", "Superprotein", article("4")),
                question("w", "a_PEPTIDE!", article("5"))]
        all_ids, included = audit.inventory(rows)
        self.assertEqual(len(all_ids), 5)
        self.assertEqual(set(included), {"z", "m", "w"})
        self.assertEqual({q["family"] for q in included.values()}, {audit.opaque("F", "a")})
        self.assertEqual((all_ids, included), audit.inventory(reversed(rows)))
        with self.assertRaises(ValueError):
            audit.inventory(rows+[rows[0]])
        with self.assertRaises(ValueError):
            audit.inventory([question("x", "Repeat", article("1"), article("01"))])

    def test_tiered_match_and_conflicts(self):
        refs = [("1", "alpha", "first"), ("2", "beta", "second"), ("3", "", "second")]
        sample = article("https://pubmed.ncbi.nlm.nih.gov/0001/", "HTTPS://DX.DOI.ORG/ALPHA", "Ｆirst!")
        self.assertEqual(audit.document(sample), refs[0])
        cases = [(("", "alpha", ""), "1"), (("1", "", "other"), "1"), (("", "", "first"), "1"),
                 (("", "", "second"), None), (("1", "beta", ""), None), (("4", "alpha", "first"), None),
                 (("", "delta", "first"), None), (("", "", ""), None)]
        for candidate, expected in cases:
            self.assertEqual(audit.matching_pmid(candidate, refs), expected)
        with self.assertRaises(ValueError):
            audit.document(article("0"))

    def test_ranking_ties_and_fusion(self):
        ranks = audit.orders("abc", ["", "abc abc abc", "abc"], [2024, 2023, 2025])
        self.assertEqual(ranks[0], [0, 1, 2])
        self.assertEqual(ranks[1], [1, 2, 0])
        self.assertEqual(ranks[2], [1, 2, 0])
        self.assertEqual(ranks[3], [2, 1, 0])
        self.assertEqual(ranks[4], [2, 0, 1])
        self.assertEqual(ranks[7], [0, 2, 1])
        self.assertEqual(audit.orders("", ["", "", ""], [1]*3), [[0, 1, 2]]*9)

    def test_duplicate_budget_and_order(self):
        q = dict(text="protein", refs=[("10", "", ""), ("11", "", "")], topic="t", family="f", year=2015)
        candidates = [dict(article("10" if i <= 20 else "11"), rank=i, year=2020) for i in range(1, 201)]
        index = {field: defaultdict(set) for field in audit.NAMES}
        row = audit.recover(q, candidates[::-1], index)
        self.assertEqual(row["hits"], [1]*9)
        with self.assertRaises(ValueError):
            audit.recover(q, candidates[:-1]+[candidates[0]], index)
        with self.assertRaises(ValueError):
            audit.recover(q, candidates[:-1], index)

    def test_candidate_overlap(self):
        rows = {"a": {("f", "q", True, False), ("g", "r", False, True)},
                "b": {("g", "r", False, False), ("f", "q", True, False)},
                "c": {("h", "s", False, False)}}
        self.assertEqual(audit.overlap(rows), dict(distinct=3, shared=2, affected=2, family_pairs=1,
                         cross_period_unlabelled=dict(aliases=1, questions=2, families=2)))

    def test_tamper_detection(self):
        sample = dict(rows=[dict(topic="a", family="f", hits=[0]*9, year=2020, gold=2)], meta=dict(families=1))
        self.assertEqual(audit.compare(sample, deepcopy(sample))["counts_checked"], 9)
        for mutation in (dict(family="g"), dict(hits=[False]*9), dict(hits=[1]*9), dict(gold=1)):
            changed = deepcopy(sample)
            changed["rows"][0].update(mutation)
            with self.assertRaises(ValueError):
                audit.compare(sample, changed)
        broken = deepcopy(sample)
        broken["meta"]["families"] = True
        with self.assertRaises(ValueError):
            audit.compare(sample, broken)
