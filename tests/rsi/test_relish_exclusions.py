"""Article inventory checks with synthetic IDs and no article or rating metadata."""
import json
from hashlib import sha256
import unittest

from scripts.evidence_lab import relish_exclusions as exclusion


class PublicationInventory(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(pmid="01", response={"a": [2, "03"], "b": ["7"]}),
            dict(pmid="3", response={"b": [1], "c": [10]}),
        ]
        self.sources = dict(first={2, 3, 5}, second={2, 8, 10})
        self.record = exclusion._record(self.rows, self.sources)
        self.pins = (exclusion._digest({2, 3, 5, 8, 10}), exclusion._digest({1, 2, 3, 7, 10}),
                     exclusion._digest(self.record["excluded"]))

    def test_numeric_normalization_and_roles(self):
        self.assertEqual(exclusion._digest({3, 10}), sha256(b"3\n10\n").hexdigest())
        self.assertEqual(self.record["seed_overlap"], 1)
        self.assertEqual(self.record["candidate_overlap"], 3)
        self.assertEqual(self.record["prior"]["unique"], 5)
        self.assertEqual(self.record["excluded"], sorted(sha256(n).hexdigest() for n in (b"2", b"3", b"10")))
        self.assertEqual(exclusion._recover(self.rows, self.record, *self.pins), {"2", "3", "10"})

    def test_membership_does_not_depend_on_rating_category(self):
        alternate = [
            dict(pmid="3", response={"a": [10, "00001"]}),
            dict(pmid="1", response={"a": [], "b": ["7", "3", 2]}),
        ]
        self.assertEqual(exclusion._record(alternate, self.sources), self.record)

    def test_tampering(self):
        hashes = self.record["excluded"]
        for mutation in [hashes[:-1], hashes[::-1], hashes+hashes[:1], hashes[:-1]+["a"*64]]:
            with self.assertRaisesRegex(ValueError, "Changed exclusion"):
                exclusion._recover(self.rows, dict(self.record, excluded=mutation), *self.pins)
        with self.assertRaisesRegex(ValueError, "Different article"):
            exclusion._recover(self.rows[:1], self.record, *self.pins)
        with self.assertRaisesRegex(ValueError, "coverage"):
            exclusion._recover(self.rows, dict(self.record, seed_overlap=0), *self.pins)

    def test_reject_non_identifiers(self):
        for value in (True, 0, "000", -1, 1.0, None, "١", "1e5", "1.2", " 12"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                exclusion._number(value)

    def test_public_manifest_without_external_inputs(self):
        record = json.loads(exclusion.MANIFEST.read_bytes())
        self.assertEqual(record["prior"], dict(unique=1382087, sha256=exclusion.PRIOR_SHA256))
        self.assertEqual(record["inventory"], dict(unique=163289, sha256=exclusion.RELISH_IDS_SHA256))
        self.assertEqual(len(record["excluded"]), 19710)
        self.assertEqual(exclusion._digest(record["excluded"]), exclusion.INTERSECTION_SHA256)
        self.assertEqual(record["excluded"], sorted(set(record["excluded"])))
        self.assertEqual((record["seed_overlap"], record["candidate_overlap"]), (294, 19538))
