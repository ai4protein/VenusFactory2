from copy import deepcopy
from unittest import TestCase

from availability import HERE, document
import check_coverage as review


class Review(TestCase):
    def test_retrieval_sample(self):
        self.assertEqual(review.audit(), (77209, 402, 860))

    def test_first_applicable_and_quarter(self):
        report = document(HERE/"inventory.json", review.INVENTORY)
        for err in range(4):
            data = deepcopy(report)
            if err == 0:
                data["flow"]["first"]["earlier"] += 1
            if err == 1:
                data["sample"]["sizes"]["fit"] -= 1
            if err == 2:
                data["sample"]["reserved"] += 4
            if err == 3:
                data["overlap"]["supplements"]["no_match"] = 82
            with self.subTest(err=err), self.assertRaises(ValueError):
                review.allocation(data, 77209)

    def test_counts_are_by_journal(self):
        prior = document(HERE/"inventory.json", review.INVENTORY)
        record = document(HERE/"opportunities.json", review.OPPORTUNITIES)
        for item in record["reviews"].values():
            item["journals"]["beneficial_install"] = 1
            item["journals"]["false_refusal"] = 1
        with self.assertRaises(ValueError):
            review.teaching(record, prior["sample"]["sizes"])

    def test_timing_and_reply_pairing(self):
        receipts = document(HERE/"capacity.json")["requests"]
        with self.assertRaises(ValueError):
            review.received(list(reversed(receipts)))
        receipts[0][1]["start"] = "2"*64
        with self.assertRaises(ValueError):
            review.received(receipts)
