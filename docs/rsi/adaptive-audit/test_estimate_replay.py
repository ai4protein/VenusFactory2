import unittest

import numpy as np
import estimate_replay as mirror
import policy_contrasts as c
from test_policy_contrasts import dummy


class IndependentEstimates(unittest.TestCase):
    def test_different_stream_blocks(self):
        rng = np.random.default_rng(175)
        for n in (3, 23, 96, 384):
            m = rng.integers(-4*c.SCALE, 4*c.SCALE, size=(34, 12, n), dtype=np.int64)
            a = c.distributions(m, draws=521)
            b = mirror.scenarios(m, draws=521)
            np.testing.assert_array_equal(a, b)

    def test_formulas(self):
        rng = np.random.default_rng(19)
        matrix = dummy()
        for k, z in sorted(matrix.items()):
            if k[-1] != 1:
                z[:] = rng.integers(0, c.SCALE+1, size=z.shape, dtype=np.int64)
        expected = mirror.independent(matrix)
        for row, value in zip(c.design(), c.paired(matrix), strict=True):
            np.testing.assert_array_equal(expected[row.name], value)
        matrix["rotated", "native", 1][0, 1] += 1
        with self.assertRaises(ValueError):
            mirror.independent(matrix)

    def test_mismatched_plan(self):
        params = dict(effects=[], comparisons=34, draws=500, seed=307294, lower_index=73)
        with self.assertRaises(ValueError):
            mirror.verify(dummy(), None, None, params)


if __name__ == "__main__":
    unittest.main()
