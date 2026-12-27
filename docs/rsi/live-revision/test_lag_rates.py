"""Synthetic checks of all seven forecasters. No data or model dependencies."""

from fractions import Fraction as Q
from random import Random
import unittest

from lag_rates import Rates


def _reference(past, losses):
    """Rebuild from individual prior records and explicitly enumerate pairs."""
    records = [row for batch in past for row in batch]
    recent = [y for batch in past[-2:] for _, _, y in batch]
    q = (sum(y for _, _, y in records) + Q(1, 2)) / (len(records) + 1)
    residuals = [(a-q)*(b-q) for i, (u, _, a) in enumerate(records)
                 for j, (v, _, b) in enumerate(records) if i != j and u == v]
    r = sum(residuals) / (len(residuals)*q*(1-q)) if residuals else Q()
    r = max(Q(), min(Q(1), r))
    winner = losses.index(min(losses))

    def mix(ys, prior, strength):
        return (sum(ys) + prior*strength) / (len(ys) + strength)

    def infer(venue, weekday):
        js = [y for v, _, y in records if venue == v]
        ds = [y for _, d, y in records if weekday == d]
        day = mix(ds, q, 8)
        pool = [q, mix(js, q, 4), day, mix(recent, q, 4), mix(js, day, 4)]
        eb = mix(js, q, (1-r)/r) if js and r else q
        return tuple(round(10**6 * x) for x in [*pool, pool[winner], eb])

    return infer


class Forecasters(unittest.TestCase):
    def test_initialization_and_unrounded_weekday(self):
        state = Rates()
        with self.assertRaises(ValueError):
            state.predict("A", 1)
        self.assertIsNone(state.observe((("A", 1, 1), ("B", 2, 0), ("C", 3, 0))))
        # Here the weekday rate is 4/9. Using 444444 ppm prematurely would
        # give combined = 555555 ppm, off by one.
        self.assertEqual(state.predict("A", 1),
                         (375000, 500000, 444444, 357143, 555556, 375000, 375000))
        self.assertEqual(state.predict("new", 1),
                         (375000, 375000, 444444, 357143, 444444, 375000, 375000))
        self.assertEqual(state.predict("new", 6),
                         (375000, 375000, 375000, 357143, 375000, 375000, 375000))

    def test_quantization_ties_to_even(self):
        for k, expected in ((0, 7812), (1, 23438)):
            state = Rates()
            state.observe(tuple(("A", 2, int(i < k)) for i in range(63)))
            self.assertEqual(state.predict("A", 2)[0], expected)

    def test_recent_counts_papers_and_drops_initialization(self):
        state = Rates()
        state.observe((("A", 1, 1),) * 3)
        state.observe((("A", 1, 0),) * 2)
        self.assertEqual(state.predict("A", 1)[3], round(Q(16, 27)*10**6))
        state.observe((("A", 1, 0),))
        values = state.predict("A", 1)
        self.assertEqual(values[3], 285714)
        self.assertEqual(values[-1], values[0])

    def test_empirical_bayes_ordered_pair_weighting(self):
        state = Rates()
        state.observe((("A", 0, 1),) * 3 + (("B", 1, 1), ("B", 1, 0))
                      + (("C", 6, 0),) * 3)
        # 12 concordant and two discordant ordered pairs yield r = 5/7.
        self.assertEqual(state.predict("A", 3)[-1], 941176)
        self.assertEqual(state.predict("C", 3)[-1], 58824)
        self.assertEqual(state.predict("new", 3)[-1], 500000)

    def test_empirical_bayes_bounds_and_missing_journal(self):
        for batch, expected in (
            ((("A", 0, 1), ("A", 0, 0), ("B", 0, 0)), 375000),
            ((("A", 0, 1), ("A", 0, 1), ("B", 0, 0), ("B", 0, 0)), 1000000),
            ((("A", 0, 1), ("A", 0, 1), ("B", 0, 0), ("C", 0, 0), ("D", 0, 0)), 1000000),
        ):
            state = Rates()
            state.observe(batch)
            self.assertEqual(state.predict("A", 0)[-1], expected)
            prediction = state.predict("missing", 0)
            self.assertEqual(prediction[-1], prediction[0])

    def test_first_minimum_selector_tie(self):
        state = Rates()
        state.observe((("A", 0, 1), ("B", 1, 0)))
        self.assertEqual(state.predict("A", 2)[:6],
                         (500000, 600000, 500000, 500000, 600000, 500000))
        state.observe((("A", 2, 1),))
        values = state.predict("A", 1)
        self.assertNotEqual(values[1], values[4])
        self.assertEqual(values[5], values[1])

    def test_selector_uses_quantized_forecasts(self):
        state = Rates()
        state.observe((("A", 0, 1),) * 2501 + (("A", 0, 0),) * 2499
                      + (("B", 0, 0), ("B", 0, 1)))
        # The exact A rate is slightly above q. Quantization removes its
        # advantage on a positive record, so q must win the tie.
        self.assertEqual(state.predict("A", 1)[:5], (500200,) * 5)
        state.observe((("A", 1, 1),))
        values = state.predict("B", 2)
        self.assertNotEqual(values[0], values[1])
        self.assertEqual(values[5], values[0])

    def test_twenty_windows_no_prediction_side_effects_or_within_batch_leakage(self):
        rng = Random(710)
        history, losses = [], [0] * 5
        forward, reverse = Rates(), Rates()
        for i in range(21):
            batch = tuple((rng.choice("ABCDE"), rng.randrange(7), rng.randrange(2))
                          for _ in range(2 + (7*i) % 9))
            if history:
                infer = _reference(history, losses)
                for venue, day, y in batch:
                    predicted = infer(venue, day)
                    self.assertEqual(forward.predict(venue, day), predicted)
                    self.assertEqual(forward.predict(venue, day), predicted)
                    for k, ppm in enumerate(predicted[:5]):
                        losses[k] += (ppm - 10**6*y)**2
                forward.predict(f"never-seen-{i}", 5)
            forward.observe(batch)
            reverse.observe(batch[::-1])
            history.append(batch)
        infer = _reference(history, losses)
        for venue in "ABCDEZ":
            for day in range(7):
                expected = infer(venue, day)
                self.assertEqual(forward.predict(venue, day), expected)
                self.assertEqual(reverse.predict(venue, day), expected)

    def test_invalid_batch_is_atomic(self):
        state = Rates()
        state.observe((("A", 6, 0),))
        before = state.predict("A", 6)
        for bad in ((), [("A", 6, 1)], (("A", 7, 0),), (("", 3, 1),),
                    (("A", 1, 1), ("B", 1, True)), (("A", 1, -1),), (("A", 6),)):
            with self.assertRaises(ValueError):
                state.observe(bad)
            self.assertEqual(state.predict("A", 6), before)
        for venue, day in (("A", -1), ("A", True), ("A", 7), (None, 0), ("", 2)):
            with self.assertRaises(ValueError):
                state.predict(venue, day)


if __name__ == "__main__":
    unittest.main()
