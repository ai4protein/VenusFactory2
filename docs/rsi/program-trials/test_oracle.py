"""Synthetic tests of the three-pool exact expectation."""

import unittest
from fractions import Fraction as F
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations
from pathlib import Path


_spec = spec_from_file_location("_local_oracle", Path(__file__).with_name("oracle.py"))
oracle = module_from_spec(_spec)
_spec.loader.exec_module(oracle)


def pool(positives, reverse=True):
    # Averaging columns one and six gives an eight-way tie if reversed.
    return [[7-i if reverse else i, i, i, i, i, i, int(i in positives)] for i in range(8)]


_FIRST = ["ifpos", ["sub", 2, "j"], 1, 0]


class OracleTests(unittest.TestCase):
    def test_identical_offer_disallowed(self):
        code = dict(sample=1, edit=0, gate=1)
        answer = oracle.exact(code, [pool(range(3)), pool(range(5)), pool([6])])
        self.assertTrue(all(type(x) is F for x in answer))
        self.assertEqual(answer, (F(3, 4), F(5, 4), 1, 0))

    def test_zero_gate_holds(self):
        code = dict(sample=1, edit=_FIRST, gate=0)
        self.assertEqual(oracle.exact(code, [pool([])]*2 + [pool([0, 1])]), (0, 0, 0, 0))

    def test_same_check_list_distinct_weights(self):
        code = dict(sample=1, edit=_FIRST, gate=1)
        episode = [pool([]), pool([], reverse=False), pool([0, 1])]
        self.assertEqual(oracle.exact(code, episode), (0, 0, 2, 1))

    def test_positive_gain(self):
        # All four changed rows contribute positively when sampled. Only
        # six of the 28 pairs miss all four and produce a zero gate score.
        code = dict(sample=1, edit=_FIRST, gate="g")
        episode = [pool([]), pool([0, 1]), pool([0, 1])]
        self.assertEqual(oracle.exact(code, episode), (0, F(1, 2), F(11, 7), F(11, 14)))

    def test_conditional_check_distribution(self):
        code = dict(sample=["ifpos", "b", ["mul", 16, "a"], 1], edit="l", gate="g")
        episode = [pool(range(8)), pool([0, 1]), pool([0, 1])]
        # With all early labels positive, only column one can have positive
        # lift. The pair needs more low-index than high-index extremes.
        p = F(9, 28)
        # Two tickets of 16 and six of 1. In the weighted part of the law
        # one boosted row has inclusion mass 16*22, one other row has 37.
        boosted = F(1, 8) + F(3*16*22, 2*463)
        other = F(1, 8) + F(3*37, 2*463)
        adopted = p*(1-F(6, 4*28)-F(3*6, 4*463))
        self.assertEqual(oracle.exact(code, episode),
                         (2, p*boosted+(1-p)*other, 2*adopted, adopted))

    def test_all_pairs_against_individual_decisions(self):
        # A slower independent calculation without grouping any histories.
        # The declared sample expression gives the incumbent rows 9 tickets
        # and all other rows one, in both phases.
        code = dict(sample=["add", 1, ["mul", 8, "h"]],
                    edit=["max", "x", ["mul", "l", 2]],
                    gate=["sub", ["add", "g", ["mul", "c", "v"]], "m"])
        early, check, target = pool([0, 2, 5, 7]), pool([0, 2, 4]), pool([0, 6, 7])
        for a, row in enumerate(early):
            row[2] = (a*3+1) % 8
        hold = [0]*5 + [120]
        tickets = [1]*6 + [9]*2
        pairs = list(combinations(range(8), 2))
        products = [tickets[i]*tickets[j] for i, j in pairs]
        law = [F(1, 112)+F(3*w, 4*sum(products)) for w in products]

        def histories(rows):
            for (i, j), p in zip(pairs, law):
                yield [[row[:6] for row in rows], tickets, 0, [i, j], [rows[i][-1], rows[j][-1]]], p

        totals = [F()]*4
        for a, pa in histories(early):
            for b, pb in histories(check):
                offer, action = oracle._ref.one(code, hold, [], None, [a, b], 1)
                weights = offer if action == "adopt" else hold
                best = sorted(target, key=lambda row: -sum(x*w for x, w in zip(row, weights)))
                values = [sum(a[-1]), sum(b[-1]), sum(r[-1] for r in best[:2]), int(action == "adopt")]
                for k, value in enumerate(values):
                    totals[k] += value*pa*pb
        self.assertTrue(0 < totals[3] < 1)
        self.assertEqual(oracle.exact(code, [early, check, target]), tuple(totals))


if __name__ == "__main__":
    unittest.main()
