"""Exercises with generated probabilities and observations only."""
from copy import deepcopy
from itertools import product
from unittest import TestCase

import numpy as np

import access_attainable as main
import check_attainable as check
import verify_attainable as peer
from access_score import cost
from availability import pack
from test_access_score import exercise


class Math(TestCase):
    def test_binary_errors(self):
        for prediction in [[10, 10, 990, 990], [500]*4, [100, 200, 300, 400]]:
            for truth in product((1, 0), repeat=4):
                correct = cost(prediction, truth)
                self.assertEqual(main.polynomial(prediction, 1) @ [1, *truth], correct)
                self.assertEqual(main.polynomial(prediction) @ [1, *truth], 4*correct)
        for invalid in [[], [999]*4, [0, 1, 2, 3], [25.5]*4]:
            with self.assertRaises(ValueError):
                main.polynomial(invalid)

    def test_share_flags_across_blocks_only(self):
        data = np.zeros((1, 12, 2, 5), dtype=np.int64)
        data[0, 0, :, 1] = (40, -10)
        data[0, 1, :, 1] = (-20, -5)
        low, high = main.point_bounds(data)
        self.assertEqual(int(low[0]), -15)
        self.assertEqual(int(high[0]), 20)
        # A block-wise maximum of 40 and a single shared flag across journals (5) are both wrong.
        direct = data[..., :1]+data[..., 1:] @ peer.BITS.T
        self.assertEqual(direct.sum(axis=1).max(axis=2).sum(), 20)

    def test_resample_indices_and_multiplicities(self):
        n, count, seed = 2, 1031, 290042
        rng = np.random.Generator(np.random.PCG64(seed))
        blocks = rng.integers(12, size=(count, 12), dtype=np.int64)
        journals = rng.integers(n, size=(count, n), dtype=np.int64)
        coeff = rng.integers(-5_000_000, 5_000_000, (3, 12, n, 5), dtype=np.int64)
        values = coeff[..., :1]+coeff[..., 1:] @ peer.BITS.T
        primary = main.maximum_draws(coeff, seed, count)
        self.assertTrue(np.array_equal(primary, peer.maximum_draws(values, seed, count)))
        for i in (0, 31, 32, 79, 80, 511, 512, 1029, 1030):
            for contrast in range(3):
                x = values[contrast, blocks[i]].sum(axis=0)
                best = max(sum(x[j, labels[j]] for j in journals[i]) for labels in product(range(16), repeat=n))
                self.assertEqual(best, primary[i, contrast])

    def test_equalities_have_different_standards(self):
        blank = {k: np.zeros((3, 5, 12, 1, 5), dtype=np.int64) for k in main.KEYS}
        fields, _ = main.stats.differences(blank)
        den = 160_000_000*12
        target = den//500
        for delta in (-1, 0, 1):
            high = [target+delta]*37
            q = [(1 if f[-1] == "gain" else -40*target+delta if f[-1] == "noninferior" else delta)
                 for f in fields]
            args = fields, 1, "a"*64, [-target]*37, high, q, np.zeros((1, 37), dtype=np.int64)
            rows, _ = main.summarize("text", args, 1)
            for item in rows:
                self.assertEqual(item[-1], int(delta < 0 if item[4] == "gain" else delta <= 0))


class Rehearsal(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stream, data, _, cls.example = exercise(2)
        cls.cells = data["cells"]

    def test_all_predictions_agree(self):
        task = "supplements"
        n, seed = 1031, main.stats.SEEDS[task]
        primary = main.summarize(task, main.evaluate(self.stream, seed, n), n)
        direct = main.summarize(task, peer.evaluate(self.stream, seed, n), n)
        self.assertEqual(pack(primary), pack(direct))
        table = list(check.rows(main.report(main.FIELDS, primary[0])))
        actual, detail = main.stats.calculate(task, *main.stats.load(self.cells, 2), n=n)
        results = list(check.rows(main.report(main.stats.FIELDS, actual)))
        self.assertEqual(check.compare(task, primary[1], detail, table, results),
                         sum(primary[1]["excluded"].values()))
        for field in ("minimum", "maximum", "ceiling", "ruled_out"):
            altered = deepcopy(primary[1])
            record = altered["contrasts"]["E_F"]
            record[field] = 10**16 if field != "ruled_out" else not record[field]
            with self.assertRaises(ValueError):
                check.compare(task, altered, detail, table, results)
        changed = deepcopy(detail)
        changed["contrasts"]["E_F"]["percentile_numerators"][0] = primary[1]["contrasts"]["E_F"]["ceiling"]+1
        with self.assertRaises(ValueError):
            check.compare(task, primary[1], changed, table, results)

    def test_stored_paths(self):
        sources, _, profile, rules, pins = self.example
        sample = dict(tasks={"t": sources}, references={"t": profile})
        verified = list(check.paths(sample, "t", pins, rules))
        self.assertEqual(pack(verified), pack(self.stream))
        bad = deepcopy(pins)
        bad[0]["numerical"] = "c"*64
        with self.assertRaises(ValueError):
            list(check.paths(sample, "t", bad, rules))

    def test_reject_incomplete_archives(self):
        copied = deepcopy(self.stream)
        copied[0][1]["results"].pop()
        with self.assertRaises(ValueError):
            main.coefficients(copied)
        with self.assertRaises(ValueError):
            peer.enumerate_costs(copied)
        with self.assertRaises(ValueError):
            main.coefficients(self.stream[::-1])
