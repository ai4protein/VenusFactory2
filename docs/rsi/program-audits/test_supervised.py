"""Synthetic checks for cross-fitted approval. No corpus or model calls."""

from copy import deepcopy
from fractions import Fraction as F
from random import Random
import unittest

from supervised import _action, fit_predict


def sample(m=0, v=(0, 1, 0), features=(0.0,) * 7):
    return dict(m=m, v=v, features=features)


def exact(panel, variant):
    """Independent dense rational equations with explicit dummy columns."""
    menus = sorted({r["m"] for journal in panel for r in journal})

    def predictors(row):
        x = [F(1)]
        if variant != "intercept":
            x.extend(F(int(row["m"] == m)) for m in menus)
        if variant == "full":
            x.extend(map(F, row["features"]))
        return x

    p = len(predictors(panel[0][0]))
    expected = []
    for held, targets in enumerate(panel):
        matrix = [[F(0)] * (p + 2) for _ in range(p)]
        for j in range(p):
            matrix[j][j] = F(1) if j else F(1, 100)
        for i, journal in enumerate(panel):
            if i == held:
                continue
            for row in journal:
                x = predictors(row)
                h, a, r = row["v"]
                xy = x + [a - h, r - h]
                for j in range(p):
                    for k in range(p + 2):
                        matrix[j][k] += x[j] * xy[k] / len(journal)
        for j in range(p):
            matrix[j] = [v / matrix[j][j] for v in matrix[j]]
            for i in range(p):
                if i != j:
                    matrix[i] = [u - matrix[i][j] * v
                                 for u, v in zip(matrix[i], matrix[j])]
        actions = []
        for row in targets:
            x = predictors(row)
            scores = [F(0)] + [sum(x[j] * matrix[j][k] for j in range(p))
                               for k in (p, p + 1)]
            actions.append(next(j for j, score in enumerate(scores)
                                if max(scores) - score <= F(1, 10**10)))
        expected.append(actions)
    return expected


class Supervised(unittest.TestCase):
    def test_exact_dense_fits(self):
        rng = Random(7813)
        panel = tuple([
            sample(rng.choice([0, 7, 13, 26]), [rng.randrange(3) for _ in range(3)],
                   [rng.randint(-4, 4) / 4 for _ in range(7)])
            for _ in range(n)] for n in [1, 7, 8, 2, 3, 9])
        original = deepcopy(panel)
        result = fit_predict(panel)
        self.assertEqual(set(result), {"intercept", "menu", "full"})
        for variant, actions in result.items():
            self.assertEqual(actions, exact(panel, variant))
            self.assertTrue(all(type(x) is int for journal in actions for x in journal))
        self.assertNotEqual(result["intercept"], result["menu"])
        self.assertNotEqual(result["menu"], result["full"])
        self.assertEqual(panel, original)

    def test_held_labels_and_journal_weights(self):
        a, b = sample(v=(1, 2, 0)), sample(v=(1, 0, 2))
        panel = [[a] * 101, [b], [sample(26, (0, 0, 0))]]
        answers = fit_predict(panel)
        for variant, rows in answers.items():
            # Training on one long and one short journal yields zero mean.
            self.assertEqual(rows[2], [0])
            self.assertEqual(rows[0], [2] * 101)
            self.assertEqual(rows[1], [1])
        for i in range(len(panel)):
            modified = deepcopy(panel)
            for row in modified[i]:
                row["v"] = (0, 2, 2)
            alternate = fit_predict(modified)
            for variant in answers:
                self.assertEqual(answers[variant][i], alternate[variant][i])

    def test_menu_and_feature_signal(self):
        x = (1.0,) + (0.0,) * 6
        y = (-1.0,) + (0.0,) * 6
        a, b = sample(1, (1, 2, 0), x), sample(1, (1, 0, 2), y)
        p = fit_predict([[a, b], (b, a)])
        self.assertEqual(p["full"], [[1, 2], [2, 1]])
        self.assertEqual(p["menu"], [[0, 0], [0, 0]])
        b = b | {"m": 26}
        q = fit_predict([[a, b], (b, a)])
        self.assertEqual(q["menu"], [[1, 2], [2, 1]])
        self.assertEqual(q["intercept"], [[0, 0], [0, 0]])

    def test_ties_and_singleton(self):
        self.assertEqual(_action([0, 1e-10]), 0)
        self.assertEqual(_action([0, 1.01e-10]), 2)
        self.assertEqual(_action([0.5, 0.5 + 0.9e-10]), 1)
        self.assertEqual(_action([0.5, 0.5 + 1.1e-10]), 2)
        for rows in fit_predict([[sample()]]).values():
            self.assertEqual(rows, [[0]])
        for rows in fit_predict([[sample(v=(0, 1, 1))], [sample()]]).values():
            self.assertEqual(rows[1], [1])

    def test_validation(self):
        bad = [None, {}, sample(True), sample(27), sample(-1), sample(v=[1, 1]),
               sample(v=[0, True, 1]), sample(v=(3, 0, 2)), sample(features=[1] * 8)]
        bad.extend(sample(features=[x] * 7) for x in
                   (False, 1.01, -1.01, float("nan"), float("inf"), "0"))
        for panel in [None, (), [[]], [{}]] + [[[r]] for r in bad]:
            with self.subTest(panel=panel), self.assertRaises(ValueError):
                fit_predict(panel)


if __name__ == "__main__":
    unittest.main()
