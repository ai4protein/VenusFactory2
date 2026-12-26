"""Synthetic title strings, code sets and hand-computed credits only."""
from collections import Counter
from math import log
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import check_operator_biblio as audit


def fixture(n=1):
    training = ["1"]
    groups = [[str(2+150*i+j) for j in range(150)] for i in range(n)]
    titles = {str(i): f"fixture {i}" for i in range(1, n*150+2)}
    labels = {p: set() for p in titles}
    rows = [dict(topic=i+1, reviews=[[[0]*16 for _ in range(3)] for _ in range(10)])
            for i in range(n)]
    # One training title gives no features with support two. All 16 methods
    # put the first ten papers first. Vary counts across the two query halves.
    for pool in range(6):
        ids = groups[0][pool*25:pool*25+25]
        for q, code in enumerate(audit.CODES):
            hits = (pool*2+q) % 11
            for p in ids[:hits]+ids[10:11]:
                labels[p].add(code)
            rows[0]["reviews"][5*(pool//3)+q][pool%3] = [1000*hits]*16
    return training, groups, titles, labels, rows


class NumericalTests(TestCase):
    def test_empty_codes_count_toward_document_frequency(self):
        titles = {"1": "alpha xy", "2": "alpha xy", "3": "beta yr", "4": "beta yr"}
        labels = {"1": {"EXP", "IMP"}, "2": {"EXP", "IMP"}, "3": set(), "4": set()}
        model = audit._learn(list(titles), titles, labels)
        self.assertEqual(model.totals, (2, 0, 0, 2, 0))
        self.assertEqual((model.n, model.length), (4, 8))
        idf, high, low = [round(10**6*log(r)) for r in (5/3, 4/3, 2/3)]
        observed = audit._vectors(model, "alpha xy")
        self.assertEqual(observed[0], (2, 2*idf, 2*high, high, 8*idf**2, 2*high, high, high))
        self.assertEqual(observed[3], observed[0])
        self.assertEqual(observed[1], (0,)*8)
        self.assertEqual(audit._vectors(model, "beta yr")[0], (0, 0, 2*low, low, 0, 0, low, low))
        repeated = audit._vectors(model, "alpha alpha xy unseen")[0]
        self.assertEqual(repeated[:5], (2, 2*idf, 2*high, 3*high//4, 36*idf**2//5))
        self.assertEqual(repeated[5], sum(22*f*8*high//((10*f+3)*8+9*4*4) for f in (1, 2)))

    def test_order_and_fusion_at_25(self):
        mixed = [(i, -i, i, i, -i, -i, i, -i) for i in range(25)]
        counts = [Counter() for _ in range(16)]
        heads = audit._heads(mixed, counts)
        for k in (0, 2, 3, 6, 9):
            self.assertEqual(heads[k], list(range(24, 14, -1)))
        for k in (1, 4, 5, 7, 10):
            self.assertEqual(heads[k], list(range(10)))
        for k in (8, 11, 12, 13, 15):
            self.assertEqual(heads[k], [0, 24, 1, 23, 2, 22, 3, 21, 4, 20])
        self.assertEqual(counts[0]["any"], 0)
        self.assertEqual(counts[8]["first"], 1)
        self.assertEqual(counts[8]["cutoff"], 0)
        expected = sorted(range(25), key=lambda i: -(2*(10**9//(61+i)) + 10**9//(85-i)))[:10]
        self.assertEqual(heads[14], expected)

    def test_real_protocol_dimensions_with_synthetic_empty_queries(self):
        a, g, t, labels, rows = fixture(300)
        result = audit.verify(a, g, t, labels, rows)
        self.assertEqual((result["groups"], result["training"], result["evaluated"]), (300, 1, 45000))
        self.assertEqual((result["pool_queries"], result["checked_cells"]), (9000, 144000))
        self.assertEqual(result["training_empty"], 1)
        self.assertEqual(result["evaluated_empty"], sum(not labels[p] for group in g for p in group))
        for j, code in enumerate(audit.CODES):
            here = result["by_code"][code]
            hits = sum((p*2+j) % 11 for p in range(6))
            self.assertEqual(here["top_ten_hits"], [hits]*16)
            self.assertEqual(here["evaluated"], hits+6)
            self.assertEqual(here["pools_with_code"], 6)
        # Identical initial scores still yield distinct reciprocal ranks.
        for j, method in enumerate(audit.METHODS):
            for field, value in result["ties"][method].items():
                self.assertEqual(value["fraction"], int(j < 8), (method, field))


class InputTests(TestCase):
    def setUp(self):
        self.args = fixture()
        self.train, self.groups, self.titles, self.labels, self.rows = self.args

    def test_incomplete_cohort_rejected(self):
        with self.assertRaisesRegex(ValueError, "Incomplete cohort"):
            audit.verify(*self.args)
        self.groups[0].pop()
        with patch.object(audit, "MIN_GROUPS", 1), self.assertRaisesRegex(ValueError, "Incomplete cohort"):
            audit.verify(*self.args)

    @patch.object(audit, "MIN_GROUPS", 1)
    def test_invalid_labels_and_identifiers(self):
        for value in ({"UNKNOWN"}, None, ["EXP"]):
            self.labels["5"] = value
            with self.assertRaisesRegex(ValueError, "publication code"):
                audit.verify(*self.args)
        self.labels["5"] = set()
        self.groups[0][0] = self.train[0]
        with self.assertRaisesRegex(ValueError, "identifier"):
            audit.verify(*self.args)

    @patch.object(audit, "MIN_GROUPS", 1)
    def test_title_aliases_missing_fields_and_bad_order(self):
        for title in ("", "A", "invalid_spacing", self.titles["1"]):
            self.titles["2"] = title
            with self.assertRaisesRegex(ValueError, "title"):
                audit.verify(*self.args)
        self.titles["2"] = "fixture 2"
        self.rows[0]["reviews"].reverse()
        with self.assertRaisesRegex(ValueError, "Credit mismatch"):
            audit.verify(*self.args)

    @patch.object(audit, "MIN_GROUPS", 1)
    def test_malformed_scores_and_tampering(self):
        score = self.rows[0]["reviews"][0][0]
        for invalid in (False, 0.0, 1, -1000, 11000):
            score[0] = invalid
            with self.assertRaisesRegex(ValueError, "integer credits"):
                audit.verify(*self.args)
        score[0] = 1000
        with self.assertRaisesRegex(ValueError, "group 1, pool 1, query 1, method 1"):
            audit.verify(*self.args)
        score[0] = 0
        self.rows[0]["topic"] = True
        with self.assertRaisesRegex(ValueError, "group index"):
            audit.verify(*self.args)
