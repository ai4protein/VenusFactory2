"""Freeze a whole message round before launch, even when all first answers are absent."""
from copy import deepcopy
import json
import unittest

import message_sets as m
from test_round_schedule import simulate, teaching


class Planned(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = teaching()[0]
        cls.simulation, cls.rows = simulate(cls.source)

    def test_mirrored_schedule(self):
        blocks = list(m.s.batches())
        for offset, phase in enumerate(("one", "two")):
            rows = [[r.key for r in batch] for batch in blocks[36*offset:36*(offset + 1)]]
            self.assertEqual(m.design.schedule(phase), rows)
        with self.assertRaises(ValueError):
            m.design.schedule("three")

    def test_round_trip(self):
        expected = self.simulation
        for phase, prior, cells in (("one", None, None), ("two", "example", self.rows[:108])):
            obj = m.s.Assignments(self.source)
            strings, pin = m.create_set(obj, phase, "experiment", prior, cells)
            texts, record = json.loads(strings), json.loads(pin)
            self.assertEqual(record["messages"], m.sha(strings))
            self.assertEqual(record["phase"], phase)
            self.assertEqual(record["earlier"], prior)
            self.assertEqual(len(record["order"]), 36)
            self.assertEqual(sum(map(len, record["order"])), 108)
            self.assertEqual(len(texts), 108)
            for group in record["order"]:
                for name, digest in group:
                    self.assertEqual(name[-1], "1" if phase == "one" else "2")
                    self.assertEqual(expected.messages[name], texts[name])
                    self.assertEqual(expected.examples[name]["request"], digest)
                    self.assertEqual(m.pack(record["evidence"][name]["locations"]),
                                     m.pack(expected.examples[name]["locations"]))

    def test_no_first_call(self):
        empty = deepcopy(self.rows[:108])
        for v in empty:
            v["rule"] = None
            v["status"] = "failed_delivery"
        raw, record = m.create_set(m.s.Assignments(self.source), "two", "trial", "prior", empty)
        self.assertTrue(all(sum(row["counts"].values()) == 6 for row in json.loads(record)["evidence"].values()))
        for number, text in json.loads(raw).items():
            payload = json.loads(text.splitlines()[-1])
            self.assertEqual(payload["original"], payload["current"])
            self.assertIsNone(payload["offers"][1])
            self.assertEqual(payload["edit"], 2)
            self.assertEqual(len(payload["examples"]), 6)

    def test_gaps(self):
        for entries in (self.rows[:107], self.rows[:108][::-1], self.rows[108:]):
            with self.assertRaises(ValueError):
                m.create_set(m.s.Assignments(self.source), "two", "trial", "key", entries)
        with self.assertRaises(ValueError):
            m.create_set(m.s.Assignments(self.source), "one", "trial", "key", [])
        with self.assertRaises(ValueError):
            m.create_set(m.s.Assignments(self.source), "two", "trial", None, None)


if __name__ == "__main__":
    unittest.main()
