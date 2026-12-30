"""Comparison labels, weighting and integer cross-bootstrap versus direct expansion."""

from unittest import TestCase, skipUnless
from importlib.util import find_spec

from contrasts import (
    ARMS,
    CHECKS,
    DEN,
    PATHS,
    TARGET,
    boot_indices,
    bootstrap,
    panel,
    point_summary,
    quantile,
    decision,
)
from fractions import Fraction as Q


def example():
    records = {a: {k: [200] * 5 for k in (*TARGET, *PATHS)} for a in ARMS}
    records["matched"]["selectors"] = {k: 180 for k in CHECKS}
    return records


class Contrasts(TestCase):
    def test_absolute_and_adaptation(self):
        records = example()
        records["matched"]["adapted"] = [200, 210, 220, 190, 240]
        records["matched"]["cold"] = [200, 195, 196, 197, 210]
        records["matched"]["rotated"] = [200, 210, 195, 197, 230]
        records["reassigned"]["adapted"] = [200, 190, 191, 197, 210]
        records["reassigned"]["cold"] = [200, 185, 187, 188, 195]
        records["absent"]["native"][-1] = 250
        r = panel(records)
        self.assertEqual(len(r), 53)
        self.assertEqual(r["learn/benefit"], 30)
        self.assertEqual(r["learn/link"], 10)
        self.assertEqual(r["learn/link_change"], 10)
        self.assertEqual(r["learn/learning_change_reassigned"], 5)
        self.assertEqual(r["learn/adapted_change_reassigned"], 10)
        self.assertEqual(r["learn/selector_ridge"], 60)
        self.assertEqual(r["judge/native_final_absent"], -50)
        self.assertEqual(r["step/learning_3"], -31)
        self.assertEqual(r["step/adapted_3"], -30)
        self.assertEqual(r["step/native_1"], 0)
        records["absent"]["cold"][0] = 199
        with self.assertRaises(ValueError):
            panel(records)

    def test_resolution(self):
        result = {k: dict(total=8 * 120 * DEN // 200, passes=True) for k in panel(example())}
        self.assertTrue(decision(result, 120)["sustained"])
        result["step/learning_3"]["passes"] = False
        self.assertFalse(decision(result, 120)["sustained"])
        result["step/learning_3"]["passes"] = True
        result["judge/native_root"]["total"] -= 1
        self.assertFalse(decision(result, 120)["sustained"])

    def test_leverage(self):
        a = [[10 * i + j for j in range(5)] for i in range(8)]
        s = point_summary(a)
        self.assertEqual(s["worst_without_block"], sum(map(sum, a[:-1])))
        self.assertEqual(s["worst_without_journal"], sum(sum(x[:-1]) for x in a))
        self.assertEqual(quantile([-3, 3], Q(1, 4)), Q(-3, 2))
        self.assertEqual(quantile([1, 2, 3], Q(1)), 3)

    @skipUnless(find_spec("numpy"), "NumPy integration exercised by numerical suite")
    def test_cross(self):
        x = [[[i * j - 3, 8 * DEN - i - j] for j in range(15)] for i in range(8)]
        seq = bootstrap(x, 139, 657)
        r = 0
        for group in boot_indices(15, 139, 657, chunk=29):
            for a, b in group:
                self.assertEqual((sum(a), sum(b)), (8, 15))
                for k, (w, v) in enumerate((([1] * 8, b), (a, [1] * 15), (a, b))):
                    expected = [
                        sum(w[i] * v[j] * x[i][j][t] for i in range(8) for j in range(15))
                        for t in (0, 1)
                    ]
                    self.assertEqual(seq[k, r].tolist(), expected)
                r += 1
        self.assertEqual(r, 139)
