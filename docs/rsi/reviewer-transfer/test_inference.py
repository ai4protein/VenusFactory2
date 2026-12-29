"""Hand-calculated contrasts and boundary checks on synthetic journals."""
from copy import deepcopy
import unittest

from inference import summarize


def panel():
    losses = {
        "matched": [[[100, 100], [98, 94], [100, 96], [99, 93],
                     [96 - 4*i, 92 - 4*i]] for i in range(3)],
        "reassigned": [[[100, 100] for _ in range(4)] + [[96, 96]] for _ in range(3)],
        "absent": [[[100, 100] for _ in range(4)] + [[92, 92]] for _ in range(3)],
    }
    fixed = {"ridge": [90, 90], "shrunk": [89, 89], "random": [100, 100]}
    return losses, fixed


class InferenceTests(unittest.TestCase):
    def test_hand_estimates(self):
        losses, fixed = panel()
        before = deepcopy((losses, fixed))
        out = summarize(losses, fixed, 10000, 91)
        self.assertEqual((losses, fixed), before)
        self.assertEqual((out["journals"], out["resamples"], out["seed"]), (2, 20000, 91))
        self.assertEqual((out["family"], out["lower_probability"]), (20, 0.0025))
        c = out["contrasts"]
        # For two journals the lower percentile reaches the smaller mean.
        expected = {"step_1": (4, 2), "step_2": (-2, -2), "step_3": (2, 1),
                    "step_4": (6, 5), "g0_g4": (10, 8),
                    "vs_reassigned": (2, 2), "vs_absent": (-2, -2),
                    "vs_ridge": (0, -2), "vs_shrunk": (-1, -3), "vs_random": (10, 8)}
        self.assertEqual(set(c), set(expected))
        for key, (gain, lower) in expected.items():
            with self.subTest(key=key):
                self.assertEqual((c[key]["mean"], c[key]["lower"]), (gain, lower))
                self.assertIs(c[key]["positive"], gain > 0)
                self.assertIs(c[key]["lower_positive"], lower > 0)
        self.assertEqual(c["g0_g4"]["lines"], [6, 10, 14])
        self.assertEqual(c["g0_g4"]["omit"], [12, 10, 8])
        self.assertEqual(c["g0_g4"]["omit_journal"], [8, 12])
        self.assertEqual(c["vs_reassigned"]["lines"], [-2, 2, 6])
        self.assertEqual(c["vs_absent"]["omit"], [0, -2, -4])
        self.assertEqual(c["vs_ridge"]["omit_journal"], [-2, 2])

    def test_integer_interpolation(self):
        # For seed 4, ten of 20,000 draws take journal zero five times.
        # Rank 9.9995 lies between sample means -1999 and 1, exactly at 0.
        # The two fixed controls perturb this by one raw unit either way.
        base = 10**28
        row = [base + 10000*i - 1999 for i in range(5)]
        losses = {k: [[row] + [[base]*5 for _ in range(4)] for _ in range(3)]
                  for k in ("matched", "reassigned", "absent")}
        fixed = {"ridge": [v+1 for v in row], "shrunk": [v-1 for v in row], "random": row}
        c = summarize(losses, fixed, 2*base, 4, 100)["contrasts"]
        self.assertEqual(c["step_1"]["lower"], 0)
        self.assertFalse(c["step_1"]["lower_positive"])
        self.assertTrue(c["step_1"]["positive"])
        self.assertEqual(c["vs_random"], c["step_1"])
        self.assertEqual(c["vs_ridge"]["lower"], 10000 / (2*base))
        self.assertTrue(c["vs_ridge"]["lower_positive"])
        self.assertEqual(c["vs_shrunk"]["lower"], -10000 / (2*base))
        self.assertFalse(c["vs_shrunk"]["lower_positive"])

    def test_invalid_parameters(self):
        for unit, seed, family in ((0, 1, 20), (-1, 1, 20), (True, 1, 20), (1.0, 1, 20),
                                   (1, None, 20), (1, False, 20), (1, 4.0, 20),
                                   (1, 1, 0), (1, 1, True), (1, 1, 1.5)):
            with self.subTest(args=(unit, seed, family)), self.assertRaises(ValueError):
                summarize(*panel(), unit, seed, family)

    def test_invalid_panels(self):
        mutations = [
            lambda x, y: x.pop("absent"),
            lambda x, y: x.update(extra=[]),
            lambda x, y: y.pop("random"),
            lambda x, y: y.update(other=[]),
            lambda x, y: x["matched"].pop(),
            lambda x, y: x["reassigned"][1].append([1, 2]),
            lambda x, y: x["absent"][2][4].pop(),
            lambda x, y: y.update(ridge=[1]),
            lambda x, y: y.update(random=(1, 2)),
            lambda x, y: y.update(shrunk=[1, 2, 3]),
            lambda x, y: y.update(random=[1, False]),
            lambda x, y: x["matched"][0][0].__setitem__(0, 1.0),
            lambda x, y: x["absent"][1][3].__setitem__(1, -1),
        ]
        for i, mutate in enumerate(mutations):
            losses, fixed = panel()
            mutate(losses, fixed)
            with self.subTest(mutation=i), self.assertRaises(ValueError):
                summarize(losses, fixed, 10000, 91)


if __name__ == "__main__":
    unittest.main()
