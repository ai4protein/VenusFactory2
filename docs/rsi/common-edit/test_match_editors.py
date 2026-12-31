"""Check propagation and selection with artificial slots only."""
from copy import deepcopy
from unittest.mock import patch
import unittest

import match_editors as m
from test_teaching import artificial, lesson
from test_case_replay import extract


def history():
    series = artificial()
    rows = []
    for v in series:
        b, name = v["block"], v["arm"]
        for g, data in enumerate(v["offers"], 1):
            if g == 1 and name != "matched":
                continue
            key = f"index25-{b:02}-{'shared' if g == 1 else name}-{g}"
            rows.append(dict(case=key, status="valid" if data else "failed_delivery", rule=data))
    return series, rows


class Selection(unittest.TestCase):
    def test_old_missing(self):
        series, rows = history()
        self.assertEqual(len(rows), 156)
        items = m.original(rows)
        self.assertEqual(items[0]["initial"], items[0]["shared"])
        self.assertEqual(items[11]["paired5"], "12r")
        self.assertIsNone(items[2]["regret"])
        rows[0]["status"] = "valid"
        with self.assertRaises(ValueError):
            m.original(rows)

    def test_guard(self):
        with patch.object(m, "document", return_value={"eligible": False}):
            with self.assertRaises(ValueError):
                m.spec("x", "a", "d")
            with self.assertRaises(ValueError):
                m.assemble("test", [], [])
        with self.assertRaises(ValueError):
            m.run(["--launch"])

    def test_procedure(self):
        data = lesson(123)
        inputs = extract(data)
        series, rows = history()
        report, _, menu = m.train.baseline(data)
        priors = m.train.Scores(m.train.fit_articles(data["fit"]), data["first"])
        banks, counts = m.cases.first_wave(menu, priors)
        # Check the independent stage regardless of the artificial opportunity rate.
        comparison, result = m.cases.compare(banks, m.cases.selectors(series))
        mirror = m.replay.History(*inputs[:2])
        reconstructed = m.replay.verify_first(mirror, report, inputs[2], counts)
        adjacent = m.verify(reconstructed, m.original(rows), comparison, result)
        self.assertEqual(adjacent["paired5"]["changed"], 0)
        self.assertEqual(adjacent["paired3"]["changed"], 0)
        self.assertFalse(result["passed"])
        altered = deepcopy(result)
        altered["selections"][7]["paired5"]["shown"] = "0" * 64
        with self.assertRaises(ValueError):
            m.verify(reconstructed, m.original(rows), comparison, altered)
        altered = deepcopy(result)
        altered["passed"] = True
        with self.assertRaises(ValueError):
            m.verify(reconstructed, m.original(rows), comparison, altered)
        self.assertEqual(counts["failed"], [])
        state = dict(eligible=True, unmet=[], controls=report, teaching=counts, seal="ok")
        with (patch.object(m, "document", side_effect=[state, {"plan": "a"}]),
              patch.object(m.stage, "matrices", return_value=inputs)):
            status, decoded = m.assemble("train", series, rows)
            self.assertFalse(status["passed"])
            self.assertEqual(status["adjacent"], adjacent)
            self.assertEqual(decoded[3], comparison)


if __name__ == "__main__":
    unittest.main()
