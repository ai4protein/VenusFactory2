"""Test the 60 comparisons and attainability of the paired label-free limits."""
from random import Random
import unittest

import edit_contrasts as q

WIDTH = 65535
ACTIONS = ("J1", "J2", "Z1", "Z2")


def profile(seed):
    rng = Random(seed)
    def one():
        return sum(1 << j for j in rng.sample(range(80), k=16))
    result = {}
    for arm in q.ARMS:
        line = {k: [one() for _ in range(5 if k in ACTIONS else 1)] for k in q.DIRECT + q.BASELINES}
        for k in ("1", "2"):
            line["Z" + k][0] = line["J" + k][0]
        result[arm] = line
    return result


def blank():
    return {a: dict.fromkeys(q.ERRORS, 0) for a in q.ARMS}


class Contrasts(unittest.TestCase):
    def test_plan(self):
        self.assertEqual(len(q.LINEAR), 51)
        self.assertEqual([v.description for v in q.TESTS if v.minimum],
                         ["D2_vs_shared", "J2_vs_shared", "L2_vs_shared", "N_vs_shared", "N_vs_static"])
        self.assertEqual(sum(k.group == "sustained" for k in q.TESTS), 12)
        self.assertEqual(len(set(q.TESTS)), 60)

    def test_signs(self):
        x = profile(55)
        errors = blank()
        errors["shared"]["missed"] = 2
        errors["paired5"]["harmful_return"] = 4
        results = q.precision(x, WIDTH, errors)
        one, other = (results[k] for k in ["paired5", "shared"])
        scores = {t.description: t.apply(results) for t in q.TESTS}
        self.assertEqual(scores["missed_reduction_vs_shared"], 32)
        self.assertEqual(scores["harmful_return_reduction_vs_shared"], -64)
        self.assertEqual(scores["J2_vs_shared"], one["J2"] - other["J2"])
        self.assertEqual(scores["L2_vs_zero"], one["L2"])
        self.assertEqual(scores["L_extra_gain"], one["J2"] - one["Z2"] - one["J1"] + one["Z1"] -
                         other["J2"] + other["Z2"] + other["J1"] - other["Z1"])
        self.assertEqual(scores["L2_paired3_vs_paired2"], results["paired3"]["L2"] - results["paired2"]["L2"])
        self.assertEqual(scores["N_vs_quadratic"], one["N"] - one["quadratic"])

    def test_common_labels(self):
        paths = [profile(i + 9) for i in range(12)]
        total = q.bounds(paths)
        def score(mask):
            rows = [q.precision(row, mask, blank()) for row in paths]
            return [sum(t.apply(w) for w in rows) for t in q.LINEAR]
        singleton = [score(1 << i) for i in range(80)]
        for j, t in enumerate(q.LINEAR):
            vals = [column[j] for column in singleton]
            self.assertEqual(total[t.description], (sum(min(0, v) for v in vals), sum(max(0, v) for v in vals)))
            if j % 11 == 0:
                marks = sum(1 << k for k, n in enumerate(vals) if n > 0)
                self.assertEqual(score(marks)[j], total[t.description][1])

    def test_interactions_cancel(self):
        profiles = [profile(223), profile(1723)]
        for v in profiles:
            v["initial"]["J2"], v["shared"]["J2"] = v["paired5"]["J2"], v["initial"]["J2"]
        profiles[1]["paired5"]["J2"] = profiles[0]["shared"]["J2"]
        profiles[1]["shared"]["J2"] = profiles[0]["paired5"]["J2"]
        # Keep first-turn masking intact on the constructed inputs.
        for v in profiles:
            for a in v.values():
                a["Z2"][0] = a["J2"][0]
        self.assertEqual(q.bounds(profiles * 6)["J2_vs_shared"], (0, 0))

    def test_invalid(self):
        x = profile(8)
        with self.assertRaises(ValueError):
            q.bounds([x])
        with self.assertRaises(ValueError):
            q.precision(x, 1 << 80, blank())
        with self.assertRaises(ValueError):
            q.precision(x, True, blank())
        for bad in (True, -1, WIDTH << 65, 1, WIDTH | (1 << 22)):
            y = profile(9)
            y["shared"]["D1"][0] = bad
            with self.assertRaises(ValueError):
                q.check_paths(y)
        x["regret"]["Z2"][0] = WIDTH
        with self.assertRaises(ValueError):
            q.check_paths(x)


if __name__ == "__main__":
    unittest.main()
