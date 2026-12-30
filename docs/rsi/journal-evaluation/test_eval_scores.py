"""Agreement tests. All rows, commitments, rules and outcomes here are artificial."""

import copy
from random import Random
import unittest
import eval_fixture as fx
import eval_examples
import eval_inputs as ei
import eval_scores as cost
import eval_alt_ranks as numeric
import eval_alt_values as second
import eval_alt_sampling as sampler
import scale_effects
import retrieval
from transport import pack


class RankTests(unittest.TestCase):
    def test_reordered_ties_and_negative_weights(self):
        rng = Random(137)
        for i in range(120):
            beta = [rng.randrange(-1200000, 1200000) for _ in range(12)]
            rows = [
                [[rng.randrange(i % 5 + 1) * 250000 for _ in range(12)] for k in range(12)]
                for u in range(4)
            ]
            truth = rng.sample(range(12), 4)
            raw = numeric.evaluate([numeric.forecast(v, beta) for v in rows], truth)
            main = dict(zip(retrieval.SCORES, retrieval.panel(rows, truth, beta), strict=True))
            self.assertEqual(pack(raw), pack(main))

    def test_full_scope_both_arms_of_opening(self):
        for scope in (4, 5):
            material, all_keys = fx.synthetic_full(scope)
            support = {k: v for k, v in all_keys.items() if k != "test"}
            beta = [17] * 12
            raw = numeric.recompute(material, support, beta, scope)
            ev = ei.evidence(material, support, scope, beta)
            self.assertEqual(pack(raw), pack(ei.encode(ev, material[0]["plan"])))
            secondary = numeric.recompute(material, all_keys, beta, scope, True)
            self.assertEqual(
                pack(secondary), pack(ei.terminal_panels(material, all_keys, scope, beta))
            )
            with self.assertRaises(ValueError):
                numeric.recompute(material, all_keys, beta, scope)
            all_keys["test"]["rows"][0][-1] = "0" * 64
            with self.assertRaises(ValueError):
                numeric.recompute(material, all_keys, beta, scope, True)


class PricingTests(unittest.TestCase):
    def test_all_comparisons_and_utilities(self):
        for g, flat in ((5, False), (4, False), (5, True)):
            ev, menus, data, ratings, truth = eval_examples.simulation(g, flat)
            for j in ev.targets:
                book = cost.prices(menus[j], truth[j])
                result, points = cost.component(book, data[j], ratings[j], g)
                ledger = second.Counterfactuals(menus[j], truth[j])
                self.assertEqual(ledger.references, book.references)
                self.assertEqual(pack(ledger.singles), pack(book.singles))
                second.check(ledger, data[j], result, points, g)
                self.assertEqual(len(points), 57 if g == 5 else 53)
                if flat:
                    self.assertEqual(set(points.values()), {0})
                    self.assertEqual(set(book.references.values()), {cost.DEN // 4})
                    self.assertEqual(set(result["matched"]["scores"]["approval"]), {cost.DEN // 4})
                changed = dict(points)
                changed["step/native_3"] -= 1
                with self.assertRaisesRegex(ValueError, "paired differences"):
                    second.check(ledger, data[j], result, changed, g)
                altered = copy.deepcopy(result)
                altered["absent"]["reset"][0]["cold"] += 1
                with self.assertRaisesRegex(ValueError, "utility numerators"):
                    second.check(ledger, data[j], altered, points, g)

    def test_malformed_choices_and_actor(self):
        options = [(5000, 4000)] * 24
        for s in ["1" * 23, "0" * 25, "1" * 23 + "2", "a" * 24, "3" * 24]:
            with self.assertRaises(ValueError):
                cost.total(s, options)
        for entry in [
            (0, None, "keep", 0, (0, 1)),
            (1, None, "install", 1, (0, 1)),
            (0, None, "restore", 1, (0, 1)),
            (0, None, "failed", 1, None),
            (0, 0, "keep", 0, (0, 0, 0)),
        ]:
            with self.assertRaises(ValueError):
                cost.menu_outcome(1, entry, [1, 2])

    def test_forced_controls_preserve_legal_set(self):
        order = [11, 50, 80]
        actual = (1, 0, "restore", 0, (0, 1, 2))
        suppressed = (1, 0, "install", 2, (0, 1, 2))
        self.assertEqual(cost.local(2, actual, suppressed, order, True), 80)
        with self.assertRaises(ValueError):
            cost.local(2, actual, suppressed, order)
        with self.assertRaises(ValueError):
            cost.local(2, actual, (1, 0, "restore", 0, (0, None, 9)), order)
        with self.assertRaises(ValueError):
            cost.path_series([(0, None, "keep", 0, (0, 0)), actual], order, "active")

    def test_ties_repeated_and_missing(self):
        self.assertEqual(
            cost.menu_outcome(2, [1, 0, "keep", 1, [0, 0, 0]], [10, 2, 3]), (0, {0: 2, 1: 3, 2: 10})
        )
        self.assertEqual(
            cost.menu_outcome(2, [1, 0, "restore", 0, [0, None, 5]], [10, 2, 3]), (2, {0: 2, 2: 10})
        )
        self.assertEqual(cost.menu_outcome(2, [1, 0, "repeat", 1, None], [10, 2, 3]), (0, {0: 2}))
        self.assertEqual(cost.menu_outcome(2, [1, 0, "failed", 1, None], [10, 2, 3]), (0, {0: 2}))

    def test_malformed_ratings_not_accepted(self):
        ev, menus, data, ratings, truth = eval_examples.simulation()
        j = ev.targets[0]
        fake = copy.deepcopy(ratings[j])
        fake["matched"]["adapted"][1][0] = (1000001,)
        with self.assertRaises(ValueError):
            cost.component(cost.prices(menus[j], truth[j]), data[j], fake, 5)


class SamplingTests(unittest.TestCase):
    def test_all_three_tails_and_deletions(self):
        for scope in (4, 5):
            names = scale_effects.names_for(scope)
            rng = Random(9321)
            matrix = [
                [{k: rng.randrange(-200_000_000, 250_000_001) for k in names} for j in range(9)]
                for b in range(8)
            ]
            report = scale_effects.summarize(matrix, scope, 523)
            original = pack(report)
            checked = sampler.verify(matrix, scope, report, 523)
            self.assertEqual(pack(report), original)
            for key in names:
                study = report["effects"][key]
                self.assertEqual(
                    min(checked[key]["without_journal"]), study["worst_without_journal"]
                )
                self.assertEqual(min(checked[key]["without_block"]), study["worst_without_block"])
            report["effects"]["learn/link"]["intervals"]["crossed"]["adjusted"][0] += 1
            with self.assertRaisesRegex(ValueError, "resampled intervals"):
                sampler.verify(matrix, scope, report, 523)

    def test_positive_and_flat_families(self):
        for v in (0, 1, cost.DEN // 200, 3 * cost.DEN // 200):
            matrix = [
                [dict.fromkeys(scale_effects.names_for(5), v) for j in range(3)] for b in range(8)
            ]
            report = scale_effects.summarize(matrix, 5, 40)
            sampler.verify(matrix, 5, report, 40)
            d = report["decision"]
            self.assertIs(d["base"]["sustained"], v >= cost.DEN // 200)
            self.assertIs(d["joint"], v >= cost.DEN // 200)
            self.assertIs(
                d["handoff"]["reaches_resolution"]["successor/authority"], v >= 3 * cost.DEN // 200
            )

    def test_fraction_and_exact_cell(self):
        q = sampler.endpoints([4, 10], 3)
        self.assertEqual(q["adjusted"], [761, 570])
        self.assertEqual(sampler.endpoints([1], 7)["lo"], [1, 7])
