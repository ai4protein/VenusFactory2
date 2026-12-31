"""Independent comparisons on artificial features and arbitrary legal shortlists."""
import copy
import json
import unittest

import numpy as np

import assess_panels as a
import frozen_panel as f
import index_inputs as i
import recount
import release_check as check
from test_panel_inference import panel
from test_sealed_routes import random_trial
from test_writing_schedule import setup, make_job, data


def synthetic():
    plan = setup()
    for _ in range(52):
        plan.accept([make_job(j, x) for j, x in plan.next()])
    return f.series(plan.result()), data()[0], plan.controls


class Readback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session, cls.example, cls.block = random_trial()
        cls.cases = cls.session.evaluate(cls.block, cls.example.support, cls.example.target.document)
        cls.stored = json.loads(i.pack(cls.cases.archive()))

    def test_all_means_and_changes(self):
        book = recount.selections(self.stored)
        self.assertEqual(book, self.cases.book)
        self.assertEqual(tuple(recount.comparison(book).values()), self.cases.limits)
        for label in [self.example.target.mask, 0, (1 << 80) - 1, 1 << 79, 123, 255]:
            actual, levels = a.summarized(book, label)
            again = recount.comparison(book, label)
            self.assertEqual(list(again), list(a.c.NAMES))
            self.assertEqual(tuple(again.values()), actual)
            independent = recount.precision(book, label)
            self.assertEqual(len(independent), 567)
            self.assertEqual({k: v * 384 for k, v in independent.items()}, levels)
            self.assertEqual(levels["L", 1, 4], levels["F", 1, 4] - levels["Z", 1, 4])

    def test_incomplete_coverage(self):
        for form in (0, 1, 2):
            broken = copy.deepcopy(self.stored)
            if form == 0:
                broken["choices"].pop()
            elif form == 1:
                broken["choices"][-1] = broken["choices"][0]
            else:
                broken["fixed"][1] = 7
            with self.assertRaises(ValueError):
                recount.selections(broken)
        with self.assertRaises(ValueError):
            recount.comparison(recount.selections(self.stored), 2 ** 80)

    def test_small_replay(self):
        pair = self.example
        sent = []
        args = ([self.block], data()[0], self.session.controls,
                {32: (pair.support, pair.target.document)}, {}, lambda _, b: sent.append(b))
        logs, _, n = check.trace(*args)
        self.assertEqual(n, 1)
        self.assertEqual(sent, [i.pack([self.stored])])
        self.assertEqual(logs, [i.sha(sent[0])])

    def test_early_bounds(self):
        report, expected = {}, {}
        for key in a.ORDER:
            frame = panel(key)
            array = np.tile(self.cases.limits, (12, len(frame.venues), 1))
            report[key] = a.ceilings(frame, array)
            expected[key] = [check.Fraction(k, 384) for k in self.cases.limits]
        check.validate(expected, report)
        report["other"]["comparisons"][3]["numerator"] += 1
        with self.assertRaises(ValueError):
            check.validate(expected, report)

    def test_submission_accounting(self):
        blocks, _, _ = synthetic()
        submissions = a.repetition(blocks)
        rows = submissions["rows"]
        self.assertEqual(len(rows), 156)
        self.assertEqual(submissions["counts"][0], 125)
        self.assertEqual(sum(x[1] == "shared" for x in rows), 12)
        self.assertTrue(all(sum(x[1] == arm for x in rows) == 48 for arm in a.ARMS))

    def test_mismatched_masks(self):
        from unittest.mock import patch
        with patch.object(f, "document", return_value={"prior": "invalid", "identical": False}):
            with self.assertRaises(ValueError):
                f.targets("unverified")
            with self.assertRaises(ValueError):
                f.projection("endpoints", "unverified")
        with self.assertRaises(ValueError):
            f.projection("teaching", "unverified")

    def test_broken_seal_before_access(self):
        from unittest.mock import patch
        digests = [str(i) * 64 for i in range(12)]
        review = dict(identical=True, episodes=2712, verified=2712, routes="digest", checked_digests=digests,
                      bounds=2712 * 32, paths_per_case=189)
        primary = dict(cases=2712, digests=digests, selections=189, public={k: k for k in a.PRIMARY})
        failures = [(dict(review, verified=2711), primary),
                    (dict(review, checked_digests=digests[:-1]), primary),
                    (dict(review, bounds=0), primary), (review, dict(primary, selections=188)),
                    (review, dict(primary, public={"unlisted.json": "a"}))]
        for first, second in failures:
            with patch.object(f, "document", side_effect=[first, second]), patch.object(f.ann, "numeric") as open_labels:
                with self.assertRaises(ValueError):
                    f.projection("endpoints", "invalid")
                open_labels.assert_not_called()

    def test_support_requires_full_archive(self):
        from unittest.mock import patch
        with patch.object(f, "written", side_effect=ValueError), patch.object(f.ann, "numeric") as open_labels:
            with self.assertRaises(ValueError):
                f.projection("observations", "invalid")
            open_labels.assert_not_called()

    def test_bad_inference(self):
        import verify_inference as verify
        self.assertEqual(verify.TESTS, a.c.NAMES)
        bad = {"same": {}, "other": {}}
        with self.assertRaises(ValueError):
            verify.check(bad, dict(assessments=bad, draws=50_000, percentiles=[40, 1250, 48749], unit=384), bad)

    def test_directions(self):
        dr = a.directions(np.tile(np.arange(-1, 2)[:, None], (1, 32)))
        self.assertEqual(dr, [dict(positive=1, negative=1, zero=1)] * 32)

    def test_malformed_series(self):
        with self.assertRaises(ValueError):
            f.series(dict(series=[]))
        row = dict(block=0, arm="matched", offers=[None] * 5)
        with self.assertRaises(ValueError):
            f.series(dict(series=[row, row]))


if __name__ == "__main__":
    unittest.main()
