"""Synthetic menus, independent support counts and consequences for writer resampling."""
from copy import deepcopy
from itertools import product
import unittest

import numpy as np

import history_coverage as coverage
from test_assessment_inputs import dummy, actors

Decision = coverage.trial.quality.Decision


class HistoryCoverage(unittest.TestCase):
    def test_every_three_choice_menu(self):
        masks = [((1 << 16) - 1) << k for k in (0, 1, 2)]
        for order in product(range(3), repeat=3):
            picks = [masks[j] for j in order]
            for a, b in product(range(3), repeat=2):
                common = dict(picks=picks, menus=[[0, 1, 2]] * 5)
                votes = {arm: dict(judgment=[None, [[b if arm == "paired5" else a] * 5]])
                         for arm in ("paired5", *coverage.REFERENCES)}
                observed = set()
                for mask in range(16):
                    # Only four edge positions can distinguish these lists.
                    truth = (mask & 3) | ((mask >> 2) << 16)
                    hits = tuple((x & truth).bit_count() for x in picks)
                    left, right = [Decision(act, hits).error for act in (a, b)]
                    if left != right:
                        observed.add(left)
                expected = [k in observed for k in coverage.trial.terms.ERRORS for _ in range(3)]
                for method in (True, False):
                    self.assertEqual(coverage.error_opportunities(dict(common=common, edits=votes), method),
                                     expected)

    def test_signed_effect_requires_opportunity(self):
        series = coverage.trial.Replays(*actors())
        positions, outcomes = dummy(n=2)
        for i, case in positions.items():
            for record in series.run(*case):
                ok = coverage.coefficients(record)
                self.assertEqual(ok, coverage.singletons(record))
                self.assertEqual(len(ok), 60)
                for mask in (0, 2**80 - 1, outcomes[i], 2**80 - 1 - outcomes[i]):
                    observed = coverage.trial.graded(record, mask)
                    for j, value in enumerate(observed["contrasts"]):
                        if not ok[j]:
                            self.assertLessEqual(value, 0)
                            if coverage.TESTS[j].group != "errors":
                                self.assertEqual(value, 0)

    def test_rare_changes(self):
        sample = coverage.draws()
        self.assertTrue(np.array_equal(sample, coverage.trial.reader.indices(12, 260611)))
        sizes = np.zeros((12, 60), dtype="int64")
        sizes[11, :2] = 1
        sizes[0, 1] = 2
        sizes[:, 2] = 1
        rows = coverage.coverage(sizes, sample)
        a, b, c, d = [rows[t.description] for t in coverage.TESTS[:4]]
        self.assertEqual(a["excluded"], ["leave_out", "quantiles"])
        self.assertEqual(b["excluded"], ["quantiles"])
        self.assertEqual(c["excluded"], [])
        self.assertEqual(d["empty_draws"], 50000)
        self.assertEqual(b["empty_draws"], int(np.sum(((sample > 0) & (sample < 11)).all(axis=1))))
        for n in (20, 21):
            fake = np.full_like(sample, 11)
            fake[:n, :] = 3
            row = coverage.coverage(sizes, fake)[coverage.TESTS[0].description]
            self.assertEqual(row["empty_draws"], n)
            self.assertEqual("quantiles" in row["excluded"], n == 21)

    def test_mismatch_between_claimed_coverage_and_graded_pairs(self):
        sample = coverage.draws()
        slots = np.zeros((12, 60), dtype="int64")
        rows = coverage.coverage(slots, sample)
        cells = np.zeros((12, 3, 60), dtype="int64")
        tests = [dict(name=q.description, checks=dict(leave_out=False, unaffected=False, quantiles=False))
                 for q in coverage.TESTS]
        panel = dict(pairs=3, tests=tests)
        coverage.compare(rows, panel, cells, sample)
        cells[0, 0, 36] = -1
        coverage.compare(rows, panel, cells, sample)
        for index, value in ((36, 1), (7, -1)):
            with self.assertRaises(ValueError):
                changed = cells.copy()
                changed[0, 0, index] = value
                coverage.compare(rows, panel, changed, sample)
        with self.assertRaises(ValueError):
            bad = deepcopy(rows)
            bad[tests[0]["name"]]["empty_draws"] -= 1
            coverage.compare(bad, panel, cells, sample)
        with self.assertRaises(ValueError):
            tests[0]["checks"]["leave_out"] = True
            coverage.compare(rows, panel, cells, sample)


if __name__ == "__main__":
    unittest.main()
