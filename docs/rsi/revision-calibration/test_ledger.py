"""Regression test for the attempt/feedback ledger order using locked output."""
import json
from unittest import TestCase

from reader_check import audit
from evolve import HERE, verify


class Ledgers(TestCase):
    def test_request_event_count_and_order(self):
        audit()
        lock = json.loads((HERE/"frozen.lock").read_bytes())
        result = verify(lock["panel"],lock)
        self.assertEqual(len(result["lines"]),9)
        self.assertTrue(all(len(line["decisions"])==4 for line in result["lines"]))

    def test_swapped_digests_are_rejected(self):
        lock = json.loads((HERE/"frozen.lock").read_bytes())
        outputs = lock["outputs"]
        a,b = "attempts.jsonl","feedback.jsonl"
        outputs[a],outputs[b] = outputs[b],outputs[a]
        with self.assertRaises(ValueError):
            verify(lock["panel"],lock)
