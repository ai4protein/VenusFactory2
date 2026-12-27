"""Aggregate replication only. No access to any protected collection."""
from copy import deepcopy
import unittest
import verify as v


class PublicReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = v.frame()
        cls.doc = v.read("eligibility_requests.json")
        cls.report = v.read("capacity.json")

    def test_snapshot(self):
        v.capacity(self.inv, self.doc, self.report)
        self.assertFalse(self.report["eligible"])
        actual = [self.report["domains"][k]["sample"]["groups"] for k, _ in v.f.TERMS]
        self.assertEqual(actual, [115, 87, 97])
        self.assertEqual(len(self.doc["attempts"]), 245)
        self.assertEqual([i for i, r in enumerate(self.doc["attempts"]) if "failure" in r], [5, 53])

    def test_historical_alias(self):
        obj = deepcopy(self.report)
        obj["earlier"] = "f"*64
        with self.assertRaises(ValueError):
            v.capacity(self.inv, self.doc, obj)

    def test_unearned_pass(self):
        for k, new in (("groups", 100), ("eligible", True), ("partial", 8), ("fit_journals", 3)):
            obj = deepcopy(self.report)
            obj["domains"]["peptide"]["sample"][k] = new
            with self.assertRaises(ValueError):
                v.capacity(self.inv, self.doc, obj)
        obj = deepcopy(self.report)
        obj["eligible"] = True
        with self.assertRaises(ValueError):
            v.capacity(self.inv, self.doc, obj)

    def test_reassigned_journal(self):
        obj = deepcopy(self.report)
        obj["coverage"]["stages"]["enzyme"]["journal_owner"]["papers"] -= 1
        with self.assertRaises(ValueError):
            v.capacity(self.inv, self.doc, obj)

    def test_combined_false_pass(self):
        obj = deepcopy(self.report)
        for name in ("enzyme", "peptide"):
            s = obj["domains"][name]["sample"]
            s["discarded"] -= 30*(100-s["groups"])
            s.update(groups=100, eligible=True)
        obj["checked"].update(record=12000, title=12000, abstract=12000)
        obj["independent"]["unique_records"] = 12000
        obj["eligible"] = True
        with self.assertRaises(ValueError):
            v.validate_counts(obj)
        with self.assertRaises(ValueError):
            v.capacity(self.inv, self.doc, obj)

    def test_bounds(self):
        for field, value in (("author", -1), ("venue", 1.0), ("record", True)):
            obj = deepcopy(self.report)
            obj["checked"][field] = value
            with self.assertRaises(ValueError):
                v.validate_counts(obj)
        obj = deepcopy(self.report)
        obj["domains"]["enzyme"]["no_doi"] = 50000
        with self.assertRaises(ValueError):
            v.validate_counts(obj)
        obj = deepcopy(self.report)
        obj["unknown_public_field"] = 0
        with self.assertRaises(ValueError):
            v.validate_counts(obj)

    def test_pinned_inputs(self):
        for change in ("doc", "report", "inventory"):
            inv, doc, report = map(deepcopy, (self.inv, self.doc, self.report))
            {"doc": doc, "report": report["coverage"], "inventory": inv}[change]["extra"] = 17
            with self.assertRaises(ValueError):
                v.capacity(inv, doc, report)

    def test_missing_failure(self):
        obj = deepcopy(self.doc)
        obj["attempts"].pop(53)
        obj["checksum"] = v.digest(b"".join(map(v.wire, obj["attempts"])))
        with self.assertRaises(ValueError):
            v.checks.validate_public(obj, self.inv)


if __name__ == "__main__":
    unittest.main()
