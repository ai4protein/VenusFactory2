"""Finite-population checks for two fixed shortlists and two reads per pool.

The sign convention is counterfactual minus retained. Tickets and lists are
fixed before either pool's labels are revealed. No archived inputs are used.
"""

from collections import Counter
from fractions import Fraction as F
from itertools import combinations, product
from math import comb
from types import SimpleNamespace
import unittest

import alarm


_PAIRS = tuple(combinations(range(8), 2))
_TICKETS = ((1, 2, 16, 4, 9, 3, 1, 6), (13, 3, 2, 1, 4, 16, 7, 1))


def _lists(width):
    # A single shared row for width one, no shared rows for width two.
    return frozenset((0, 1)), frozenset((width, width + 1))


def _design(tickets):
    mass = {pair: tickets[pair[0]] * tickets[pair[1]] for pair in _PAIRS}
    z = sum(mass.values())
    return {pair: F(1, 4*len(_PAIRS)) + F(3*w, 4*z) for pair, w in mass.items()}


def _difference(choices, labels):
    a, h = choices
    return sum(labels[i] for i in a-h) - sum(labels[i] for i in h-a)


def _population(widths):
    """Bit k records the k-th differing position, indexed across both pools."""
    menus = tuple(map(_lists, widths))
    positions = [(p, i) for p, (a, h) in enumerate(menus) for i in sorted(a ^ h)]
    designs = tuple(map(_design, _TICKETS))
    masks = Counter()
    for first, second in product(_PAIRS, repeat=2):
        seen = sum(1 << k for k, (p, i) in enumerate(positions) if i in (first, second)[p])
        masks[seen] += designs[0][first]*designs[1][second]
    gains = []
    for bits in product((0, 1), repeat=len(positions)):
        values = [dict(), dict()]
        for (p, i), y in zip(positions, reversed(bits), strict=True):
            values[p][i] = y
        gains.append(sum(_difference(m, y) for m, y in zip(menus, values)))
    return masks, gains


def _enumerate(menu, tickets, labels):
    """Return each pair's probability, contribution to the mean, and bounds."""
    design = _design(tickets)
    pi = [sum(prob for pair, prob in design.items() if i in pair) for i in range(8)]
    cells = {}
    a, h = menu
    for pair, prob in design.items():
        centered = {i: (labels[i]-F(1, 2))/pi[i] for i in pair}
        contribution = (sum(centered.get(i, 0) for i in a)
                        - sum(centered.get(i, 0) for i in h)) * F(1, 2)
        # Optimize over all 64 completions, without using the analytic bounds.
        possible = []
        for unseen in product((0, 1), repeat=6):
            filled = dict(zip([i for i in range(8) if i not in pair], unseen, strict=True))
            filled.update((i, labels[i]) for i in pair)
            possible.append(_difference(menu, filled))
        cells[pair] = prob, contribution, min(possible), max(possible)
    return cells


def _millionths(x):
    whole, rem = divmod(x.numerator * 1000000, x.denominator)
    return whole + int(2*rem > x.denominator or (2*rem == x.denominator and whole % 2))


class Identification(unittest.TestCase):
    def test_complete_difference_inverse_probability(self):
        # A full observation requires just the differing bits, not all 16 labels.
        checked = 0
        for widths in product(range(2), repeat=2):
            masks, gains = _population(widths)
            full = len(gains) - 1
            probability = masks[full]
            self.assertEqual(sum(masks.values()), 1)
            self.assertGreater(probability, 0)
            expected = F(1)
            for w, tickets in zip(widths, _TICKETS):
                if w:
                    expected *= _design(tickets)[(0, 2)]
            self.assertEqual(probability, expected)
            for labels, gain in enumerate(gains):
                # Zero for incomplete draws. In the remaining draws the
                # estimator can be evaluated using visible labels alone.
                estimate = sum(prob * max(F(), F(gains[labels & mask], 2)) / probability
                               for mask, prob in masks.items() if mask == full)
                self.assertEqual(estimate, max(F(), F(gain, 2)))
                checked += 1
        self.assertEqual(checked, 25)

    def test_full_order_contrast_rules_out_unbiased_partial_estimator(self):
        # For a fixed sampled pair in each pool, the expectation of any
        # statistic can only depend on the bits observed by that pair.
        # Thus every possible coefficient multiplying each such statistic
        # in the alternating sum vanishes when at least one bit is missing.
        checked = 0
        for widths in product(range(3), repeat=2):
            if max(widths) < 2:
                continue
            masks, gains = _population(widths)
            self.assertEqual(sum(masks.values()), 1)
            self.assertEqual(masks[len(gains)-1], 0)
            signs = [(-1)**i.bit_count() for i in range(len(gains))]
            for seen in masks:
                by_observation = Counter()
                for labels, sign in enumerate(signs):
                    by_observation[seen & labels] += sign
                self.assertTrue(all(x == 0 for x in by_observation.values()))
            # Signed gain has no such obstruction. Its positive part does.
            self.assertEqual(sum(s*x for s, x in zip(signs, gains)), 0)
            contrast = sum(s*max(0, x) for s, x in zip(signs, gains)) * F(1, 2)
            t = sum(widths)
            self.assertEqual(contrast, -F(comb(2*t-2, t-1), 2))
            self.assertNotEqual(contrast, 0)
            checked += len(gains)
        self.assertEqual(checked, 416)

    def test_nonuniform_alarm_distributions_and_reading_diagnostics(self):
        examples = [
            ((0, 0), ((), (0, 1)), _TICKETS),
            # Equal labels can trigger a weighted alarm despite an exact tie.
            ((1, 0), ((0, 2), (4,)), _TICKETS),
            ((0, 1), ((3,), (0,)), _TICKETS[::-1]),
            ((2, 0), ((0, 2), (1,)), _TICKETS),
            ((0, 2), ((4,), (0, 1)), _TICKETS[::-1]),
            ((1, 1), ((2,), (2,)), ((1, 16)*4, (16, 1)*4)),
            ((1, 2), ((0, 4), (0, 1, 2)), _TICKETS),
            ((2, 1), ((2, 3), (0,)), _TICKETS[::-1]),
            ((2, 2), ((1, 2), (0, 3)), ((2, 7, 5, 3, 13, 11, 9, 1), _TICKETS[1])),
        ]
        witnessed = set()
        for widths, positives, tickets in examples:
            menus = tuple(map(_lists, widths))
            labels = [tuple(int(i in pos) for i in range(8)) for pos in positives]
            truth = sum(_difference(m, y) for m, y in zip(menus, labels))
            pools = [[[((i+j) % 8) for j in range(6)] + [y[i]] for i in range(8)]
                     for y in labels]
            tables, laws = [], []
            for menu, w, y in zip(menus, tickets, labels):
                cells = _enumerate(menu, w, y)
                tables.append(cells)
                expected = Counter()
                for pair, (prob, x, low, high) in cells.items():
                    expected[x] += prob
                    observed = tuple(y[i] for i in pair)
                    self.assertEqual(alarm.bounds(menu, pair, observed), (low, high))
                counts, den = alarm.law(menu, w, y)
                self.assertEqual({k: F(v, den) for k, v in counts.items()}, dict(expected))
                laws.append((counts, den))

            mean = chance = clipped = coverage = F()
            representatives = {}
            # A label belongs to a difference if toggling it changes the
            # signed quantity. Zero width is excluded from coverage reporting.
            needed = []
            for menu, y in zip(menus, labels):
                required = set()
                for i in range(8):
                    switched = list(y)
                    switched[i] ^= 1
                    if _difference(menu, y) != _difference(menu, switched):
                        required.add(i)
                needed.append(required)
            cost = sum(map(len, needed))
            for a, b in product(_PAIRS, repeat=2):
                p, x, lo1, hi1 = tables[0][a]
                q, y, lo2, hi2 = tables[1][b]
                mean += p*q*(x+y)
                if x+y > 0:
                    chance += p*q
                    clipped += p*q*(x+y)
                complete = cost > 0 and needed[0].issubset(a) and needed[1].issubset(b)
                if complete:
                    coverage += p*q
                state = (lo1+lo2 > 0, hi1+hi2 <= 0, x+y > 0, complete)
                representatives.setdefault(state, (a, b))
            self.assertEqual(mean, F(truth, 2))
            self.assertEqual(alarm.exact(*laws), (mean, chance, clipped))
            excess = clipped-max(F(), mean)
            self.assertGreaterEqual(excess, 0)
            for (certain, refuted, signal, complete), pairs in representatives.items():
                readings = [SimpleNamespace(request=SimpleNamespace(pair=pair, weights=w),
                                             labels=tuple(y[i] for i in pair))
                            for pair, w, y in zip(pairs, tickets, labels)]
                result = alarm.measure(pools, menus, readings, truth, signal)
                expected = dict(comparison=int(cost > 0), impossible=int(cost > 0 and coverage == 0),
                                reallocatable=int(0 < cost <= 4 and coverage == 0),
                                complete=int(complete), complete_mass=_millionths(coverage),
                                certain=int(certain), unresolved=int(not (certain or refuted)),
                                certain_alarm=int(certain and signal),
                                refuted_alarm=int(refuted and signal),
                                alarm_mass=_millionths(chance),
                                false_mass=_millionths(chance) if truth <= 0 else 0,
                                missed_mass=_millionths(1-chance) if truth > 0 else 0,
                                excess=_millionths(excess))
                self.assertEqual(result, expected)
                witnessed.update(k for k, value in expected.items() if value)
        self.assertEqual(witnessed, set(expected))


if __name__ == "__main__":
    unittest.main()
