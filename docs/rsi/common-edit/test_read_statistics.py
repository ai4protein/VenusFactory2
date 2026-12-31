"""A full numerical readback is required even on null effects and tied intervals."""
import unittest
import numpy as np
import read_statistics as direct
import edit_statistics as primary
from test_edit_statistics import frame


class Draws(unittest.TestCase):
    def test_equivalence(self):
        f = frame()
        x = np.random.default_rng(7002).integers(-75, 83, size=(12, 59, 60), dtype=np.int64)
        x[:, :, 1] = 0
        x[:, :, 18] = 1
        x[8:, :, 32] -= 36
        report = primary.analyze(f, x)
        self.assertEqual(len(direct.verify(report, x, f.groups, f.omit, f.endpoint)), 64)
        report["indices"][1] = "5" * 64
        with self.assertRaises(ValueError):
            direct.verify(report, x, f.groups, f.omit, f.endpoint)

    def test_single_draw(self):
        rng = np.random.default_rng(881)
        x = rng.integers(-60, 90, size=(12, 19, 60), dtype=np.int64)
        wa = np.array([list(range(12)), [3] * 12])
        ja = np.array([list(range(19)), [5] * 19])
        draws = direct.resample(x, wa, ja, cap=1)
        np.testing.assert_array_equal(draws[2, 1], x[3, 5] * 12 * 19)
        np.testing.assert_array_equal(draws[0, 1], x[3].sum(axis=0) * 12)
        np.testing.assert_array_equal(draws[1, 1], x[:, 5].sum(axis=0) * 19)
        for kind in range(3):
            np.testing.assert_array_equal(draws[kind, 0], x.sum(axis=(0, 1)))


if __name__ == "__main__":
    unittest.main()
