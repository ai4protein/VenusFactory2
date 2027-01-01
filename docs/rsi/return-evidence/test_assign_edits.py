"""Reject incomplete histories, reordered slots and corrupted disclosure metadata."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
import json
import unittest

from archive_client import pack
import assign_edits as audit
import paired_edits as paired
from test_round_schedule import teaching, simulate
from exercise_edits import example
from random import Random


class Reconstructed(TestCase):
    @classmethod
    def setUpClass(cls):
        source, controls, _ = teaching(444)
        state, rows = simulate(source)
        cases = audit.messages.s.cases
        keys = ("shared", "paired2", "paired3", "paired4", "paired5")
        checks = {b: dict(different=[cases.difference(v[a], v[b]) for v in source.choices])
                  for a, b in zip(keys, keys[1:])}
        cls.selection = dict(adjacent=checks, gaps=cases.separation(source.choices)[0],
                             selections=source.receipts)
        cls.state, cls.rows = state, rows
        cls.entries = state.release()["assignments"]
        cls.replay = paired.Replays(source.fit, controls, source.base, source.programs, cls.entries)

    def check_messages(self, evidence=None, selection=None):
        return audit.audit(self.rows, self.state.messages,
                           self.state.examples if evidence is None else evidence,
                           self.selection if selection is None else selection)

    def test_order(self):
        self.assertEqual(audit.restore(self.rows), self.entries)
        for rows in (self.rows[1:], self.rows[::-1], self.rows + [self.rows[0]]):
            with self.assertRaises(ValueError):
                audit.restore(rows)
        altered = deepcopy(self.rows)
        altered[0]["status"] = "valid"
        with self.assertRaises(ValueError):
            audit.restore(altered)

    def test_gap_and_visible_error(self):
        report = self.check_messages()
        self.assertEqual(len(report["details"]), 216)
        self.assertEqual(len(report["pairs"]), 864)
        self.assertTrue(all(r["same_other_fields"] for r in report["pairs"] if r["edit"] == 1))
        self.assertTrue(all(r["examples"] == 0 for r in report["pairs"] if r["same_request"]))
        for col, arm in (("adjacent", "paired2"), ("gaps", "regret")):
            wrong = deepcopy(self.selection)
            wrong[col][arm]["different"][6] += 1
            with self.assertRaises(ValueError):
                self.check_messages(selection=wrong)
        receipts = deepcopy(self.state.examples)
        receipts["rev27-05-shared-2"]["counts"]["missed"] += 1
        with self.assertRaises(ValueError):
            self.check_messages(evidence=receipts)

    def test_replay(self):
        rng = Random(99)
        lists = paired.first.t.lists
        observed = lists.Marked.load(*example(rng))
        data, values = example(rng)
        with self.assertRaises(ValueError):
            self.replay.run(observed, lists.Marked.load(data, values))
        target = lists.Document.load(data)
        with patch.object(self.replay.other, "read", return_value={}):
            with self.assertRaises(ValueError):
                self.replay.run(observed, target)
        records = self.replay.run(observed, target)
        before = paired.extremes(records)
        after = [paired.graded(area, lists.flags(values)) for area in records]
        values = [v["contrasts"] for v in after]
        paired.within(values, before)
        values[0][0] = 100000
        with self.assertRaises(ValueError):
            paired.within(values, before)
        with patch.object(paired.other, "tally", return_value={}):
            with self.assertRaises(ValueError):
                paired.graded(records[0], 0)
        raw = json.loads(pack(records))
        self.assertEqual(before, paired.extremes(raw))

    def test_no_shortcuts(self):
        with patch.object(audit, "document", side_effect=ValueError):
            with self.assertRaises(ValueError):
                audit.account("bad")
        for args in ([], ["--begin"], ["--begin", "x"]):
            with self.assertRaises(ValueError):
                audit.run(args)


if __name__ == "__main__":
    unittest.main()
