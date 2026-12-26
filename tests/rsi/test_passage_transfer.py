"""Tests for one ordered observation per donor slot and topic."""
from collections import Counter
from copy import deepcopy
import unittest

from scripts.evidence_lab import passage_transfer as transfer
from scripts.evidence_lab.fetch_passage_titles import projection


def paths():
    rules = {"new": transfer.ix.trial.FIXED["trial_all"],
             "old": transfer.ix.trial.FIXED["keep"]}
    suppliers = {c: Counter({("old", "new"): 12, ("old", "old"): 1}) for c in transfer.C}
    return rules, {}, suppliers


def topic(i):
    # With the first two columns fixed, the parent forgoes all positive gains.
    values = [0, 10, 0, 0, 30, 0, 0, 0, 50]
    return dict(topic=i, pools=[[25]+[25+x]*15 for x in values])


class TestPassage(unittest.TestCase):
    def test_single_order_and_failed_slots(self):
        rules, _, suppliers = paths()
        first, second = transfer.ordered(topic(10)["pools"], rules, suppliers)
        self.assertEqual(first, Counter({(5, 15, 25): 36, (0, 0, 0): 3}))
        self.assertEqual(second, first)

    def test_missing_supplier(self):
        rules, _, suppliers = paths()
        suppliers[2].clear()
        with self.assertRaises(ValueError):
            transfer.ordered(topic(1)["pools"], rules, suppliers)

    def test_cost_accounting(self):
        costs = transfer.costs({"gate": 0}, 2, Counter({
            (-1, 2, 5): 2, (1, -1, 3): 1, (2, 1, -8): 1, (1, 1, 3): 1}))
        self.assertEqual(dict(costs), dict(tried=3, withdrawn=2, reject_trial=4, reject_final=10,
                                           trial_harm=1, false_accept=8, false_rollback=6))

    def test_calibration_and_assessment_are_disjoint(self):
        fake = dict(train=[topic(i) for i in range(15)], test=[topic(i+20) for i in range(25)])
        fake["meta"] = {k: dict(retained_topics=[r["topic"] for r in v]) for k, v in fake.items()}
        targets = {(f"{c}-{arm}", g): (None, None, None)
                   for arm in transfer.ARMS for c in transfer.C for g in transfer.G}
        compiled = ({}, {}, targets)
        a = transfer.analyse(fake, paths(), compiled)
        self.assertFalse(a["decisions"]["sufficient"])
        self.assertFalse(a["decisions"]["sustained"])
        changed = deepcopy(fake)
        changed["test"][0]["pools"][-1] = [25]+[0]*15
        b = transfer.analyse(changed, paths(), compiled)
        self.assertEqual(a["fitted"], b["fitted"])
        self.assertNotEqual(a["results"]["panels"], b["results"]["panels"])
        changed["test"][0]["topic"] = changed["meta"]["test"]["retained_topics"][0] = 1
        with self.assertRaises(ValueError):
            transfer.analyse(changed, paths(), compiled)

    def test_only_identifier_and_title_are_retained(self):
        record = (b"<PubmedArticle><MedlineCitation><PMID>1</PMID><Article>"
                  b"<ArticleTitle>X<i>Y</i></ArticleTitle><Abstract>ignored</Abstract>"
                  b"</Article></MedlineCitation></PubmedArticle>")
        self.assertEqual(projection(b"<r>"+record+b"</r>"), {"1": "XY"})
        with self.assertRaises(ValueError):
            projection(b"<r>"+record*2+b"</r>")
