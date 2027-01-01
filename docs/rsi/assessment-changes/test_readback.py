"""Negative controls for the short public check on fictional submissions."""
from copy import deepcopy
import json
from unittest import TestCase

import public_scores
import readback
from test_public_scores import demo


class PublicReview(TestCase):
    @classmethod
    def setUpClass(cls):
        table, moves, sample = demo()
        result = public_scores.reproduce(table, moves, sample, draws=150)
        cls.source = [table, sample, sum((i+i//11) % 7 < 3 for i in range(230)),
                      json.loads(result["statistics.json"]), json.loads(result["trajectories.json"]),
                      moves, result["scores.csv"]]

    def test_matches_published_precision(self):
        total = readback.check(*self.source)
        self.assertEqual(total["fixed"]["n"], 230)
        self.assertEqual(len(total), 181)
        readback.check_numbers(0.666666666667, 2/3)
        for value in (True, float("nan"), 0.666666666666):
            self.assertRaises(ValueError, readback.check_numbers, value, 2/3)

    def test_changes(self):
        args = deepcopy(self.source)
        args[2] -= 1
        self.assertRaisesRegex(ValueError, "persistence", readback.check, *args)

    def test_generation(self):
        args = deepcopy(self.source)
        args[4]["swapped.G3"]["scores"]["C"] += 0.001
        self.assertRaisesRegex(ValueError, "numeric", readback.check, *args)

    def test_contrast(self):
        args = deepcopy(self.source)
        args[3]["contrasts"]["J.G5-G3.credit"]["numerator"] += 1
        self.assertRaisesRegex(ValueError, "J.G5-G3.credit", readback.check, *args)

    def test_exported_rows(self):
        args = deepcopy(self.source)
        args[-1] = args[-1].replace(b"paired,3,", b"paired,2,")
        self.assertRaises(ValueError, readback.check, *args)

    def test_incorrect_conclusion(self):
        args = deepcopy(self.source)
        item = args[3]["families"]["decisions"]
        item["supported"] = not item["supported"]
        self.assertRaises(ValueError, readback.check, *args)
