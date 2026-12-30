"""Independent arithmetic examples for the export tables."""

import unittest
from copy import deepcopy

import evidence_tables as t
import external_recount as r


class EvidenceTableTests(unittest.TestCase):
    def test_standardized_csv(self):
        self.assertEqual(t.export([{"a": "x,y", "b": -2}]), b'a,b\n"x,y",-2\n')
        for rows in ([{"a": "=2+3"}], [{"a": 1}, {"b": 2}], []):
            with self.assertRaises(ValueError):
                t.export(rows)

    def test_quantile_denominators(self):
        interval = {"lo": [-1, 10], "hi": [1, 20], "adjusted": [-1, 4]}
        entry = {
            "total": r.SCALE // 2,
            "denominator": r.SCALE,
            "signs": [7, 200],
            "intervals": dict.fromkeys(t.INTERVALS, interval),
            "worst_without_block": 7 * 232 * r.DEN // 2,
            "worst_without_journal": 8 * 231 * r.DEN // 4,
            "passes": False,
        }
        (row,) = t.effects({"effects": {"a": entry}}, {"reasons": {"a": ["low"]}, "below_resolution": []})
        self.assertEqual(row["estimate"], "0.5000000000")
        self.assertEqual(row["min_omit_one_block"], "0.5000000000")
        self.assertEqual(row["min_omit_one_journal"], "0.2500000000")
        self.assertEqual(row["crossed_adjusted"], "-0.2500000000")
        self.assertEqual(row["failed_conditions"], "low")

    def test_subgroups_are_partitions(self):
        def group(n):
            return {
                "n": n,
                "effects": {
                    "a": {
                        "numerator": 2 * n,
                        "denominator": n * 8 * r.DEN,
                        "positive_units": n,
                        "zero_units": 0,
                        "negative_units": 0,
                    }
                },
            }

        parts = {
            "represented": group(168),
            "outside_fit_and_writing": group(64),
            "strict_year": group(59),
            "boundary_tie": group(173),
            "outside_and_strict": group(17),
        }
        overall = {"effects": {"a": {"total": 464}}}
        self.assertEqual(len(list(t.checks_by_subset(parts, overall))), 5)
        for key in ("represented", "boundary_tie"):
            modified = deepcopy(parts)
            modified[key]["effects"]["a"]["numerator"] += 1
            with self.assertRaises(ValueError):
                list(t.checks_by_subset(modified, overall))

    def test_trajectory_identity(self):
        row = dict.fromkeys((*t.METRICS, *r.NAMED), 0)
        row.update(Y=4, L=3, C=1, H=-1, R=5)
        data = {"history": {arm: [dict(row) for _ in range(5)] for arm in r.ARMS}}
        self.assertEqual(len(list(t.trajectory(data))), 15)
        data["history"]["matched"][3]["L"] = 2
        with self.assertRaises(ValueError):
            list(t.trajectory(data))


if __name__ == "__main__":
    unittest.main()
