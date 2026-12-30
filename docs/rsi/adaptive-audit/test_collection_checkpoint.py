import copy
import unittest
from unittest.mock import patch
import collection_checkpoint as ck


class CollectionCheckpoint(unittest.TestCase):
    def setUp(self):
        rows = ck.source.lines(ck.STOP)
        self.prior = rows[-7]
        self.tail = rows[-6:]

    def test_preserved_no_response(self):
        original, when = ck.verified()
        self.assertEqual(original[-1], self.prior)
        self.assertEqual(when, ck.stamp(self.tail[-1]))
        self.assertEqual(sum(row["event"] == "recorded" for row in original), 45)
        with patch.object(ck, "PIN", "a"*64), self.assertRaises(ValueError):
            ck.verified()

    def test_response_or_hard_denial_is_not_a_transport_outage(self):
        for status in (200, 400, 401, 403, 404, 410, 429, 500):
            for pos in (1, 3, 5):
                events = copy.deepcopy(self.tail)
                events[pos]["status"] = status
                with self.assertRaises(ValueError):
                    ck.validate_suffix(self.prior, events)

    def test_item_receipt_and_delay(self):
        for pos, key, value in ((0, "item", "another"), (1, "event", "received"),
                                (5, "stop", False), (2, "utc", self.tail[1]["utc"]),
                                (3, "attempt", 3), (4, "attempt", 2)):
            events = copy.deepcopy(self.tail)
            events[pos][key] = value
            with self.assertRaises(ValueError):
                ck.validate_suffix(self.prior, events)
        with self.assertRaises(ValueError):
            ck.validate_suffix(self.prior, self.tail[:-1])
