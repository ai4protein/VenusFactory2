"""Self-check the exposed-data pilot, then reproduce its numerical report."""
import json
from pathlib import Path
import runpy
import unittest

path = Path(__file__).with_name("direct_feasibility.py")
pilot = runpy.run_path(str(path))


class DirectDecisionTests(unittest.TestCase):
    def test_signs_and_tie_breaking(self):
        pools = [[100]+[140]*15, [100]+[130]*15, [100]+[80]*15,
                 [100]+[120]*15, [100]+[80]*15, [100]+[200]*15]+[[100]*16]*3
        row = pilot["summarize"]([[pools]])
        self.assertEqual(row["trials"], 30)
        self.assertEqual(row["offers"], 45)
        self.assertEqual(row["positive_groups"], 1)
        self.assertEqual(row["negative_groups"], 1)
        self.assertEqual(row["false_continuation_bp"], 300)
        self.assertEqual(row["missed_after_withdrawal_bp"], 1500)
        self.assertEqual(row["perfect_review_bound_pp"], .2)
        self.assertTrue(row["exceeds_margin"])

    def test_all_ties_are_preserved(self):
        result = pilot["summarize"]([[[[500]*16]*9]])
        self.assertEqual(result["offers"], 45)
        self.assertEqual(result["trials"], 0)
        self.assertFalse(result["exceeds_margin"])

    def test_empty_or_partial(self):
        for value in ([], [[[[0]*16]*8]], [[[[0]*15]*9]]):
            with self.assertRaises(ValueError):
                pilot["summarize"](value)

    def test_exposed_panels(self):
        self.assertEqual(pilot["assess"](path.parents[2]), json.loads(path.with_suffix(".json").read_bytes()))


if __name__ == "__main__":
    unittest.main()
