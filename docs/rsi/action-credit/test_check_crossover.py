"""Analytical fixtures for both orders of the two-stage swap, no study files."""
from hashlib import sha256
import unittest

import bank
import check_crossover as cc


def batch(index, groups):
    offers, outcomes = [], {}
    for group in groups:
        journals = tuple(f"journal-{group}-{i}" for i in range(6))
        for s in (1, 2, 3):
            for i in range(s):
                name = f"p{index}-{s}-{i}"
                key = f"{group}/{name}"
                # All three starting judges refuse, even with a +1000 intercept.
                offers.append(cc.ac.r.Offer(key, f"s{index}-{s}", name, journals,
                                            (-220_000_000,)*2, (10, 10)))
                outcomes[key] = (2*s, 2*s)
    return bank.Batch(tuple(offers), outcomes)


def fixtures():
    # Formula 1 enters only with evidence and then always withdraws.
    # Formula 2 refuses but would accept if paired with formula 1's entry.
    forms = [cc.wire(cc.ac.parse(cc.ac.IDENTITY))]
    for trial, keep in ((["sub", "observed", "parent"], ["neg", "parent"]),
                        (0, ["sub", 1, "parent"])):
        forms.append(cc.wire(dict(trial_delta=trial, keep_delta=keep,
                                  trial_weight=1, keep_weight=1)))
    lines, pairs = {}, {}
    for i in range(4):
        for arm in ("restart", "sham", "inherit"):
            key = f"{i}-{arm}"
            sequence = [0 if i == 0 else 2, 2, 1, 2, 2 if i != 3 else 1]
            lines[key] = [dict(generation=g, submitted=forms[n] if n else None, installed=forms[n])
                          for g, n in enumerate(sequence, 1)]
            for kind in ("submitted", "installed"):
                pairs[f"{key}/{kind}/1-3"] = [sequence[0], 1]
                pairs[f"{key}/{kind}/3-5"] = [1, sequence[4]]

    def expected(m, n, parent):
        results = {}
        for mode in ("linked", "reassigned", "absent"):
            action = "R"
            if m == 1 and mode != "absent":
                action = "A" if n == 2 or n == 0 and parent != "original" else "W"
            count = 1 if mode == "absent" else 10
            # 10 groups by 3 sources. Each source has total weight 6.
            # Per case B = 20 and source-averaged C = (4 + 8 + 12) / 3 = 8.
            gains = {"R": 0, "W": 3600, "A": 5040}
            results[mode] = dict(net=[gains[action]]*count, divisor_per_fit=72_000_000,
                                 hash=sha256(action.encode()*(count*60)).hexdigest())
        return results

    report = {"formulas": forms}
    crossed = {"pairs": pairs, "missing": [f"0-{a}/submitted/1-3" for a in ("inherit", "sham", "restart")]}
    for panel in ("first", "second"):
        report[panel] = {"scores": {}}
        crossed[panel] = {"corners": {}}
        for parent in cc.PARENTS:
            report[panel]["scores"][parent] = {str(k): expected(k, k, parent) for k in range(3)}
            crossed[panel]["corners"][parent] = {
                f"{m}-{n}": expected(m, n, parent) for m, n in ((0, 1), (1, 0), (2, 1), (1, 2), (1, 1))}
    return batch, {"lines": lines}, report, crossed


class CheckCross(unittest.TestCase):
    def test_forced_continuation(self):
        _, _, report, _ = fixtures()
        offers = batch(3, [43]).offers
        formula = report["formulas"][2]
        rejected, forced = cc.ballot("original", offers, None, formula, cc.forced(formula))
        self.assertEqual(set(rejected), {"R"})
        self.assertEqual(set(forced), {"A"})

    def test_analytical_cross(self):
        self.assertEqual(cc.verify(*fixtures()),
                         dict(pairs=48, pairs_using_identity_for_failure=3, original_hashes=54,
                              hybrid_hashes=90, fit_returns=1008))

    def test_broken_corner(self):
        args = fixtures()
        args[3]["first"]["corners"]["original"]["1-2"]["reassigned"]["net"][4] -= 1
        with self.assertRaisesRegex(ValueError, "hybrid"):
            cc.verify(*args)
        args = fixtures()
        args[2]["first"]["scores"]["original"]["0"]["absent"]["hash"] = "changed"
        with self.assertRaisesRegex(ValueError, "original/0"):
            cc.verify(*args)

    def test_swapped_pair(self):
        args = fixtures()
        args[3]["pairs"]["0-sham/submitted/1-3"].reverse()
        with self.assertRaisesRegex(ValueError, "pair mapping"):
            cc.verify(*args)
        args = fixtures()
        args[3]["missing"].pop()
        with self.assertRaisesRegex(ValueError, "failure substitutions"):
            cc.verify(*args)
