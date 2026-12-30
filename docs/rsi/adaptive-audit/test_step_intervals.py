from unittest.mock import patch
import unittest

import numpy as np

import step_intervals as s


class StepIntervals(unittest.TestCase):
    def test_scalar_draws_at_both_design_limits(self):
        for n in (2, 96, 384):
            rng = np.random.default_rng(n)
            data = rng.integers(-2*s.SCALE, 2*s.SCALE+1, size=(3, 12, n), dtype=np.int64)
            draws = 15
            a, b = [np.random.Generator(np.random.PCG64(i)) for i in (307294, 307295)]
            expected = []
            for _ in range(draws):
                writers, journals = a.integers(12, size=12), b.integers(n, size=n)
                expected.append(data[:, writers, :][:, :, journals].sum(axis=(1, 2)))
            for size in (1, 7, 127):
                np.testing.assert_array_equal(s.crossed(data, draws, size), np.array(expected).T)

    def test_constants_and_ties(self):
        x = np.zeros((2, 12, 384), dtype=np.int64)
        x[1] = -2*s.SCALE
        y = s.crossed(x, 7)
        self.assertTrue(np.all(y[0] == 0))
        self.assertTrue(np.all(y[1] == -2*s.SCALE*12*384))
        self.assertEqual(s.components(np.array([3, -2, 0, 1, 0])), (2, 1, 2, 4, -2, 2))

    def test_bad_inputs(self):
        for bad in (np.ones((1, 12, 3)), np.zeros((1, 11, 3), dtype=np.int64),
                    np.full((1, 12, 3), 2*s.SCALE+1, dtype=np.int64)):
            with self.assertRaises(ValueError):
                s.crossed(bad, 1)

    def test_discontinuous_history_is_rejected(self):
        meta = dict(blocks=12, journals=96)
        one = dict(history="matched", block="0", generation="0", journal_slot="0",
                   draft=s.SCALE, judge=s.SCALE, native=s.SCALE, judge_empty=s.SCALE)
        with patch.object(s, "records", return_value=[one, one]), self.assertRaisesRegex(ValueError, "repeated"):
            s.differences(meta)
        with patch.object(s, "records", return_value=[]), self.assertRaisesRegex(ValueError, "paired"):
            s.differences(meta)

    def test_alignment_and_signed_memory_change(self):
        def rows(file, meta, keys):
            b = int(file[5:7])
            for i, h in enumerate(s.ARMS):
                for g in range(6):
                    for j in range(96):
                        value = s.SCALE//2+b+j
                        gain = max(0, g-1)*i
                        yield dict(history=h, generation=g, journal_slot=j, block=b,
                                   draft=value+g, judge=value-g+gain, native=value,
                                   judge_empty=value+3*g)
        with patch.object(s, "records", side_effect=rows):
            values = s.differences(dict(blocks=12, journals=96))
        self.assertEqual(values.shape, (60, 12, 96))
        for a, (h, k, g) in zip(values, s.KEYS, strict=True):
            delta = -1 + (s.ARMS.index(h) if g >= 2 else 0)
            self.assertTrue(np.all(a == dict(draft=1, judge=delta, native=0, benefit=delta-3)[k]))
