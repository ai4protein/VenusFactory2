"""Reference checks for the 34 directional tests and their sampling units."""
from collections import Counter
import unittest

import numpy as np
import policy_contrasts as c


def dummy():
    keys = {t[1:] for term in c.design() for t in term.terms}
    keys.update((h, m, 1) for h in c.GROUPS for m in ("draft", "judge", "native", "judge_empty"))
    return {key: np.full((12, 8), c.SCALE//2, dtype=np.int64) for key in keys}


class Effects(unittest.TestCase):
    def test_identity(self):
        values = dummy()
        self.assertEqual(c.paired(values).shape, (34, 12, 8))
        self.assertTrue((c.paired(values) == 0).all())
        values["rotated", "judge", 1][5, 3] += 1
        with self.assertRaises(ValueError):
            c.paired(values)

    def test_contrasts(self):
        values = dummy()
        for n in range(2, 6):
            values["matched", "judge", n] += 7*n
            values["matched", "judge_empty", n] += 3*n
        values["rotated", "judge", 5] += 1
        values["matched", "flat_first", 5] += 17
        rows = {spec.name: v for spec, v in zip(c.design(), c.paired(values), strict=True)}
        self.assertEqual(len(rows), 34)
        for name, target in (("judgment_change", 35), ("benefit_change", 20),
                             ("benefit_vs_rotated", 19), ("judgment_vs_withheld", 35),
                             ("benefit_step_3", 4), ("benefit_step_2", 8), ("fewer_flat_audits", 17)):
            self.assertTrue((rows[name] == target).all(), name)
        self.assertEqual({q.name for q in c.design() if q.minimum},
                         {"judgment_change", "benefit_change", "active_change"})

    def test_bootstrap(self):
        # Index observations literally, without weight matrices. Cross a batch boundary.
        gen = np.random.default_rng(522)
        a = gen.integers(-c.SCALE, c.SCALE, (34, 12, 9), dtype=np.int64)
        v = c.distributions(a, draws=261)
        left = np.random.Generator(np.random.PCG64(c.SEED))
        right = np.random.Generator(np.random.PCG64(c.SEED+1))
        for draw in range(261):
            b = left.integers(12, size=12, dtype=np.int64)
            j = right.integers(9, size=9, dtype=np.int64)
            if draw not in (0, 1, 2, 33, 255, 256, 260):
                continue
            for pos in range(34):
                m = a[pos]
                self.assertEqual(int(m[b].sum()), v[0, pos, draw])
                self.assertEqual(int(m[:, j].sum()), v[1, pos, draw])
                self.assertEqual(int(m[b][:, j].sum()), v[2, pos, draw])

    def test_intervals(self):
        a = np.full((34, 12, 8), c.SCALE//100, dtype=np.int64)
        a[0] //= 5
        a[1] = 0
        a[2, 1:] = 0
        B = 12*8
        draws = np.full((3, 34, c.DRAWS), c.SCALE//100*B, dtype=np.int64)
        draws[:, 0] //= 5
        draws[:, 1] = 0
        draws[1, 3, :74] = -1
        result = c.describe(a, draws)
        self.assertEqual(result["lower_index"], 73)
        self.assertEqual(result["bounds"], [1250, 48749])
        by = result["effects"]
        self.assertTrue(by[0]["directional"])
        self.assertFalse(by[0]["magnitude"])
        self.assertFalse(by[1]["passes"])
        self.assertEqual(min(by[2]["omitted_worst"]), 0)
        self.assertFalse(by[2]["directional"])
        self.assertFalse(by[3]["passes"])
        self.assertTrue(all(b["passes"] for b in by[4:]))
        self.assertEqual(Counter(result["criteria"].values()), {True: 3, False: 1})
        self.assertFalse(result["all_groups"])

    def test_dimensions(self):
        values = dummy()
        values["matched", "native", 5] = np.ones((1, 8), dtype=np.int64)
        with self.assertRaises(ValueError):
            c.paired(values)


if __name__ == "__main__":
    unittest.main()
