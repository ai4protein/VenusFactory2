"""Round-trip generated tables and reject changes to each kind of attribution."""
import unittest

import access_contributions as writer
import check_access_parts as reader
from availability import pack, sha
from test_access_archive import fixture
from test_access_score import exercise


def tables():
    fit, _, receipts = fixture()
    _, files, _, payload = exercise()
    groups, labels, params, library, _ = payload
    design = writer.design
    original = design.original(fit, groups[0], 0, design.choices.library(receipts))
    primary = writer.table(files["cells"], 1)
    records = [sha(pack(original))]
    a, b = writer.summarize("trial", groups, labels, library, params, records, primary)
    means = {}
    for arm in reader.ARMS:
        for g in range(1, 6):
            values = [primary[0, i, arm, g] for i in range(12)]
            means["trial", arm, g] = {k: writer.quotient(sum(row[k] for row in values), 12)
                                      for k in ("C", "D", "A", "J", "E")}
    one = list(reader.rows(writer.report(writer.FUNCTIONS, a)))
    two = list(reader.rows(writer.report(writer.SEQUENCE, b)))
    return one, two, means, {"trial": 1}


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.points, cls.actions, cls.means, cls.groups = tables()

    def test_all(self):
        self.assertEqual(reader.functions(self.points, self.means, self.groups), 54)
        self.assertEqual(reader.offers(self.actions, self.means, self.groups), 60)

    def test_functions(self):
        for key in ("n", "value00", "value01", "value10", "value11", "first", "second",
                    "gain", "interaction", "positive_blocks"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                reader.functions([{**self.points[0], key: "20"}, *self.points[1:]], self.means, self.groups)
        self.assertRaises(ValueError, reader.functions, self.points[1:], self.means, self.groups)
        self.assertRaises(ValueError, reader.functions, self.points+[self.points[0]], self.means, self.groups)

    def test_offers(self):
        for key in ("outcome", "n", "help", "harm", "gain_units", "sum_gain", "mean_gain", "contribution"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                reader.offers([{**self.actions[0], key: "23"}, *self.actions[1:]], self.means, self.groups)
        self.assertRaises(ValueError, reader.offers, self.actions[:-1], self.means, self.groups)
        self.assertRaises(ValueError, reader.offers, self.actions+[self.actions[-1]], self.means, self.groups)
