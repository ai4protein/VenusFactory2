"""Synthetic checks only. Run with python -B -m unittest test_competence."""
from math import exp, fsum
import unittest

from competence import METHODS, fit, predict


def proposal(score, correct, literal=0.0, exact=0.0):
    return dict(nonempty=True, correct=correct, features=[literal, exact, score]+[0.0]*7)


class CompetenceTests(unittest.TestCase):
    def test_feature_order_and_no_side_information(self):
        class OnlyFeatures(dict):
            def __getitem__(self, key):
                if key not in ("features", "nonempty"):
                    raise AssertionError("Unexpected predictor input")
                return super().__getitem__(key)

        # A missing proposal supplies neither a label nor a feature vector.
        rows = [proposal(0.25, True), proposal(0.75, False),
                proposal(0.75, False), {"nonempty": False}]
        state = fit(rows)
        expected = ("rate", "exact", "literal", "cosine", "isotonic", "ridge")
        self.assertEqual(METHODS, expected)
        for literal, exact in ((1.0, 0.0), (0.0, 1.0)):
            row = OnlyFeatures(proposal(0.3, False, literal, exact))
            row.update(literal=not literal, available=True, year=2021)
            out = predict(state, row)
            self.assertEqual(tuple(out), expected)
            self.assertEqual(out["rate"], 1/3)
            self.assertEqual(out["literal"], literal)
            self.assertEqual(out["exact"], exact)
            self.assertEqual(out["cosine"], 0.3)
            self.assertTrue(all(type(p) is float and 0 <= p <= 1 for p in out.values()))
            self.assertEqual(out, predict(state, dict(nonempty=True, features=row["features"])))
        blank = OnlyFeatures(nonempty=False, features=None)
        self.assertEqual(predict(state, blank), dict.fromkeys(expected, 0.0))
        self.assertEqual(fit(rows[:-1]), state)

    def test_no_training_recommendations(self):
        for rows in ([], [{"nonempty": False, "features": None, "correct": False}]):
            with self.assertRaisesRegex(ValueError, "No nonempty"):
                fit(rows)

    def test_tied_pava_weighting_endpoints_and_interpolation(self):
        rows = [proposal(0.1, False), proposal(0.3, True), proposal(0.3, False),
                proposal(0.3, True), proposal(0.5, False), proposal(0.9, True)]
        # The 2/3 and 0/1 cells pool to 2/4, with flat interpolation inside.
        for order in (rows, rows[::-1], rows[2:]+rows[:2]):
            state = fit(order)
            self.assertEqual(state.knots, (0.1, 0.3, 0.5, 0.9))
            self.assertEqual(state.levels, (0, 0.5, 0.5, 1))
            for x, y in [(0, 0), (0.2, 0.25), (0.3, 0.5), (0.4, 0.5),
                         (0.5, 0.5), (0.7, 0.75), (0.9, 1), (1, 1)]:
                self.assertAlmostEqual(predict(state, proposal(x, False))["isotonic"], y)

    def test_pava_cascade_and_single_knot(self):
        rows = [proposal(i/10, label) for i, label in enumerate([False, True, True, False, False])]
        self.assertEqual(fit(rows).levels, (0, 0.5, 0.5, 0.5, 0.5))
        state = fit([proposal(0.5, y) for y in (False, True, False)])
        for x in (0, 0.5, 1):
            self.assertEqual(predict(state, proposal(x, True))["isotonic"], 1/3)

    def test_one_class_and_intercept_penalty(self):
        for label in (True, False):
            n = 17
            state = fit([proposal(0, label)]*n)
            result = predict(state, proposal(0, not label))
            p = result["ridge"]
            self.assertTrue(0 < p < 1)
            self.assertEqual(result["isotonic"], float(label))
            self.assertEqual(result["rate"], float(label))
            self.assertAlmostEqual(state.coefficients[0], n*(label-p), delta=1e-10)
            self.assertEqual(state.coefficients[1:], (0.0,)*10)
            self.assertLessEqual(state.gradient_inf, 1e-10)

    def test_summed_not_mean_loss_and_collinear_features(self):
        rows = [dict(nonempty=True, correct=True, features=[1.0]*10)]*30
        state = fit(rows)
        p = predict(state, rows[0])["ridge"]
        for b in state.coefficients:
            self.assertAlmostEqual(b, 30*(1-p), delta=1e-10)
        self.assertLess(p, predict(fit(rows+rows), rows[0])["ridge"])

    def test_gradient_against_unsigned_likelihood(self):
        rows = []
        for i in range(137):
            features = [float(i % 2), float(i % 3 == 0)]
            features.extend(((j*i+3*j) % 23)/22 for j in range(1, 9))
            rows.append(dict(features=features, nonempty=True, correct=i % 5 < 3))
        state = fit(rows)
        beta = state.coefficients
        self.assertEqual(len(beta), 11)
        design = [[1.0, *r["features"]] for r in rows]
        residual = []
        for x, row in zip(design, rows, strict=True):
            score = fsum(a*b for a, b in zip(x, beta, strict=True))
            p = 1/(1+exp(-score))
            self.assertAlmostEqual(predict(state, row)["ridge"], p)
            residual.append(p-row["correct"])
        norm = max(abs(b+fsum(x[j]*e for x, e in zip(design, residual, strict=True)))
                   for j, b in enumerate(beta))
        self.assertLessEqual(norm, 1e-10)
        self.assertLessEqual(state.gradient_inf, 1e-10)
        self.assertAlmostEqual(norm, state.gradient_inf, delta=1e-13)

    def test_invalid_inputs(self):
        state = fit([proposal(0, True)])
        for features in (None, [], [0.0]*9, [0.0]*11, [float("nan")]*10,
                         [float("inf")]*10, [1.01]*10, [-0.001]*10):
            row = dict(features=features, nonempty=True, correct=False)
            with self.assertRaises(ValueError):
                fit([row])
            with self.assertRaises(ValueError):
                predict(state, row)
        with self.assertRaises(ValueError):
            fit([proposal(0.3, None)])


if __name__ == "__main__":
    unittest.main()
