"""Public checks of the external selection, entirely from aggregate records."""
from copy import deepcopy
import unittest

import check_deposit as read


class Public(unittest.TestCase):
    def test_checked(self):
        a, b, fit, held, enough = read.audit()
        self.assertTrue(0 < a <= 64800 and 0 <= b <= 72)
        self.assertEqual(enough, fit >= 32 and held >= 64)

    def test_receipts(self):
        data = read.document(read.intake.REPORT)
        for fault in range(7):
            copy = deepcopy(data)
            if fault == 0:
                copy["trace"].pop()
            elif fault == 1:
                copy["periods"][0]["works"] += 1
            elif fault == 2:
                copy["trace"][0][1]["status"] = 429
            elif fault == 3:
                copy["trace"][0][1]["wait"] = 20000
            elif fault == 4:
                copy["trace"][-1][0]["url"] = "a"*64
            elif fault == 5:
                copy["distinct"] = copy["returned"]+1
            else:
                copy["clipped"] += 1
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                read.collection(copy)

    def test_selection_mismatch(self):
        entry = read.document(read.HERE/"sample.json", read.SAMPLE)
        for fault in range(5):
            copy = deepcopy(entry)
            if fault == 0:
                copy["results"]["sufficient"] = not copy["results"]["sufficient"]
            elif fault == 1:
                copy["flow"]["first"]["eligible"] += 1
            elif fault == 2:
                copy["flow"]["sources"]["med_articles"] += 1
            elif fault == 3:
                copy["results"]["sizes"]["assessment"] -= 1
            else:
                copy["results"]["minimum"]["fit"] += 1
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                read.sample(copy, copy["flow"]["assessed"])
