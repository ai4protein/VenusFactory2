"""Hand-constructed transfer cohorts. No external inputs or decision policies."""
from fractions import Fraction as Q
from math import exp, fsum
import unittest
from unittest.mock import patch

from audit_episodes import verify, _gains
from competence import fit


# Hash order of the original bin indices for 20 and 40 bins.
ORDER20 = (8, 0, 19, 13, 1, 7, 18, 9, 15, 2, 12, 3, 16, 14, 10, 5, 4, 6, 11, 17)
ORDER40 = (8, 0, 19, 13, 39, 1, 37, 36, 23, 7, 21, 28, 25, 29, 33, 18, 9, 24, 22, 31,
           32, 15, 2, 12, 26, 38, 3, 20, 16, 14, 10, 27, 5, 34, 4, 6, 11, 30, 35, 17)


def row(year, i, journal, outcome):
    return dict(year=year, q=f"{year}-{i}", journal=f"J{journal:03}", literal=False,
                available=outcome is not None, correct=outcome is True,
                nonempty=outcome is not None, features=None if outcome is None else [0.0]*10)


def training():
    # The 2019 rate, isotonic and ridge all give 1/2. Rate wins their 2020 tie.
    return [row(2019, 0, 0, True), row(2019, 1, 0, False),
            *(row(2020, i, 1, True) for i in range(3))]


def intercept_probability(n, hits):
    """Independent solution of b+n*sigmoid(b)=hits for zero features."""
    lo, hi = -float(n), float(n)
    for _ in range(70):
        b = (lo+hi)/2
        if b+n/(1+exp(-b)) > hits:
            hi = b
        else:
            lo = b
    return 1/(1+exp(-b))


def fitted_probabilities():
    # The protocol rounds losses computed with the actual frozen coefficients.
    # Even a converged fit can differ from a bisection root at the 12th decimal.
    rows = training()
    return tuple(1/(1+exp(-fit(data).coefficients[0])) for data in (rows[2:], rows))


def cohort(order=ORDER20, extra=False):
    rows = training()
    for i in range(len(order)):
        for j in range(20):
            # Nineteen proposals and one abstention in each journal.
            rows.append(row(2021, i*20+j, i, None if j == 19 else j < i % 20))
    if extra:
        # Two short journals break the load tie into bins 0 and 1 respectively.
        rows.extend([row(2021, 800, 87, True), row(2021, 801, 87, True),
                     row(2021, 802, 86, False)])
    changes = (*fitted_probabilities(), 1.0)
    candidates = (*changes, fsum(changes)/3)

    def expected(i, p):
        hits = i % 20 + (2 if extra and i == 0 else 0)
        misses = 19 - i % 20 + (1 if extra and i == 1 else 0)
        gain = (hits+misses)*250_000_000_000
        gain -= hits*round((1-p)**2*10**12) + misses*round(p**2*10**12)
        return Q(gain, (hits+misses+1)*10**8)

    waves = []
    for k in range(0, len(order), 4):
        waves.append(tuple(tuple(expected(i, p) for i in order[k:k+4]) for p in candidates))
    return rows, tuple(tuple(waves[k:k+5]) for k in range(0, len(waves), 5))


class AuditTests(unittest.TestCase):
    def test_fitted_probabilities_against_independent_roots(self):
        last, pooled = fitted_probabilities()
        self.assertAlmostEqual(last, intercept_probability(3, 3), delta=1e-10)
        self.assertAlmostEqual(pooled, intercept_probability(5, 4), delta=1e-10)

    def test_all_gains_and_year_recurrence(self):
        rows, episodes = cohort(ORDER40)
        check = verify(rows[::-1], "rate", episodes)
        self.assertEqual(check, dict(episodes=2, queries=800, journals=40,
                                     recurring_journals=2, recurring_queries=40,
                                     bin_sizes=[20]*40))

    def test_largest_first_whole_journals_and_load_tie(self):
        rows, episodes = cohort(extra=True)
        stats = verify(rows, "rate", episodes)
        self.assertEqual(stats["bin_sizes"], [22 if i == 0 else 21 if i == 1 else 20
                                              for i in ORDER20])
        # Reverse the small journals' loads without changing their labels.
        rows[-2]["journal"] = rows[-1]["journal"]
        with self.assertRaises(ValueError):
            verify(rows, "rate", episodes)

    def test_no_recommendations_and_cap(self):
        rows = training()+[row(2021, i, i % 180, None) for i in range(3600)]
        empty = (((Q(0),)*4,)*4,)*5
        stats = verify(rows, "rate", (empty,)*8)
        self.assertEqual(stats["episodes"], 8)
        self.assertEqual(sum(stats["bin_sizes"]), 3600)
        self.assertEqual(len(stats["bin_sizes"]), 160)
        with self.assertRaises(ValueError):
            verify(rows, "rate", (empty,)*9)

    def test_insufficient_support(self):
        for n, journals in ((399, 20), (400, 19), (0, 0)):
            rows = training()+[row(2021, i, i % journals, None) for i in range(n)]
            self.assertEqual(verify(rows, "rate", ())["episodes"], 0)
            for bad in ([], ((),)):
                with self.assertRaises(ValueError):
                    verify(rows, "rate", bad)

    def test_reference_order_and_duplicate_query(self):
        rows, episodes = cohort()
        with self.assertRaisesRegex(ValueError, "reference"):
            verify(rows, "isotonic", episodes)
        for duplicate in (rows[0], rows[-1]):
            with self.assertRaisesRegex(ValueError, "duplicate"):
                verify(rows+[dict(duplicate)], "rate", episodes)
        with self.assertRaises(ValueError):
            verify(rows[2:], "rate", episodes)

    def test_reject_swapped_axes_mutations_and_inexact_values(self):
        rows, episodes = cohort()
        first, *other = episodes[0]
        a, b, c, d = first
        for bad in ((b, a, c, d), (a[::-1], b, c, d), (a, b, c, c),
                    ((float(a[0]), *a[1:]), b, c, d), (a, b, c, (*d[:3], d[3]+Q(1, 10**12))),
                    list(first), (a, b, c), (a, b, c, d[:3])):
            with self.assertRaises(ValueError):
                verify(rows, "rate", ((bad, *other),))

    def test_round_losses_before_subtraction(self):
        # Losses in trillionths are 0.16 and 0.64. Rounding their difference
        # would give zero rather than the required difference of minus one.
        def fake_predict(state, view):
            self.assertEqual(set(view), {"features", "nonempty"})
            return {"rate": 4e-7, "ridge": 8e-7, "isotonic": 8e-7}

        sample = [row(2021, 0, 0, False), row(2021, 1, 0, None)]
        with patch("audit_episodes.predict", fake_predict):
            self.assertEqual(_gains(sample, "rate", (None,)*3), (Q(-1, 2*10**8),)*4)


if __name__ == "__main__":
    unittest.main()
