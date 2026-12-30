import itertools
import unittest

import decision_limits as d
from test_decision_tracks import fixture

np = d.np


class DecisionResolution(unittest.TestCase):
    def test_writer_omissions_agree_with_direct_count(self):
        for n in (1, 4, 8):
            count = 513
            test = d.missed_writers(n, count)
            rng = np.random.default_rng(307294)
            sampled = rng.integers(n, size=(count, n))
            for mask, actual in enumerate(test):
                direct = np.all((mask & (1 << sampled)) == 0, axis=1).sum()
                self.assertEqual(actual, direct)

    def test_all_writer_subsets(self):
        result = d.resolution()
        self.assertEqual(sum(row["subsets"] for row in result), 4096)
        self.assertEqual(result[0]["minimum"], 50_000)
        self.assertEqual(result[-1]["maximum"], 0)
        self.assertTrue(all(r["minimum"] <= r["maximum"] for r in result))

    def test_positive_rescaling_preserves_order(self):
        a, b, c = [d.p.Polynomial.parse("rank", x) for x in ("2b -3cd", "6b -9cd", "-2b 3cd")]
        self.assertEqual(d.primitive(a), d.primitive(b))
        self.assertNotEqual(d.primitive(a), d.primitive(c))
        from rank_data import ranking
        bank = np.random.default_rng(814).integers(0, 1_000_001, size=(11, 12, 12))
        bank[0] = 0
        np.testing.assert_array_equal(ranking(a, bank), ranking(b, bank))

    def test_extremal_ranks_attain_algebraic_limit(self):
        rng = np.random.default_rng(121)
        for _ in range(20):
            pairs = rng.integers(4, size=(2, 3, 5), dtype=np.int64)
            diff = d.vectors(4, pairs[0])-d.vectors(4, pairs[1])
            possible = np.array(list(itertools.product((1, 12), repeat=4)))
            self.assertTrue(np.array_equal(d.upper(diff), (diff @ possible.T).max(axis=1)))
            self.assertTrue(np.array_equal(d.upper(diff), d.upper(-diff)))
            ab = d.upper(diff.sum(axis=0))
            self.assertLessEqual(ab, d.upper(diff).sum())
        with self.assertRaises(ValueError):
            d.upper(np.ones((2, 3), dtype=np.int64))

    def test_selection_identity_and_order(self):
        menu = np.zeros((1, 5, 14), dtype=np.int16)
        menu[..., 1:4] = [2, 4, -1]
        menu[..., 8] = [1, 0, 1, 0, 1]
        np.testing.assert_array_equal(d.winner(menu), [[4, 2, 4, 2, 4]])
        menu[0, 1, 8] = 2
        with self.assertRaises(ValueError):
            d.winner(menu)
        with self.assertRaises(ValueError):
            d.vectors(3, np.array([[3]], dtype=np.int64))

    def test_identical_controls_and_raw_panel_check(self):
        import outcome_data as out
        from test_reference_walk import questions
        choices, ref, observed = fixture(n=4)
        for k in list(choices):
            choices[k] = choices[0, "matched"]
        offers = {(b, arm): path for (_, arm), path in choices.items() for b in range(12)}
        trace = d.t.generate(0, choices, ref, observed)
        u, j, _ = d.measure(offers, ref, 4, [trace]*12)
        held = d.t.d.Endpoint(questions(900, 4))
        raw = out.assigned(choices, 0, ref, held, trace)[0]
        values = {key: np.stack([q]*12) for key, q in raw.items()}
        for i, term in enumerate(d.criteria.design()):
            x = term.raw(values)
            name = term.name
            if name == d.FLAT:
                np.testing.assert_array_equal(x, u[i]*d.FACTOR)
                np.testing.assert_array_equal(x.sum(axis=0), j[i]*d.FACTOR)
            else:
                self.assertTrue(np.all(np.abs(x) <= u[i]*d.FACTOR))
                self.assertTrue(np.all(np.abs(x.sum(axis=0)) <= j[i]*d.FACTOR))
                if name.endswith(("_vs_rotated", "_vs_withheld")):
                    self.assertTrue(np.all(u[i] == 0))
