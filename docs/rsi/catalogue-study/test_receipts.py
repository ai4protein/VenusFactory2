"""Fail closed on inconsistent sources or an incorrectly released comparison."""
import unittest

import citation_budget
import verify


class Receipts(unittest.TestCase):
    def test_expected_result(self):
        obj = verify.read()
        citation_budget.verify(obj)
        self.assertEqual(verify.audit(obj),dict(required=240,quota=400,hits=2,
                                                errors={"URLError":3}))
        self.assertEqual(obj["above"],0)
        self.assertFalse(obj["proceed"])

    def test_ledger(self):
        for mode in ("missing","extra","unexpected","incomplete","bytes","time","date"):
            obj = verify.read()
            events = obj["receipts"]
            if mode=="missing":
                events.pop(0)
            elif mode=="extra":
                events.append(events[-1])
            elif mode=="unexpected":
                events[0]["source"] += "?"
            elif mode=="incomplete":
                events.pop()
            elif mode=="bytes":
                events[-1]["sha256"] = events[1]["sha256"]
            elif mode=="time":
                events[-1]["utc"] = events[0]["utc"]
            else:
                obj["tied_dates"] += 1
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                verify.audit(obj)

    def test_source_agreement(self):
        for name in ("release","pairs","counts","projection"):
            obj = verify.read()
            obj["receipts"][-1][name] = "mismatch"
            with self.subTest(name=name), self.assertRaises(ValueError):
                citation_budget.verify(obj)

    def test_budget_logic(self):
        for name in ("proceed","above","expectation","best","quota"):
            obj = verify.read()
            if name in obj:
                obj[name] = True
            else:
                obj["batches"][0][name] = 99
            with self.subTest(name=name), self.assertRaises(ValueError):
                citation_budget.verify(obj)
