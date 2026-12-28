"""Synthetic checks for the two observed bits and the final delayed audit."""

from copy import deepcopy
from itertools import combinations
from random import Random
import unittest
from unittest.mock import patch

import delayed_check as d


def _pool(positive=(), shift=2):
    return [[7 - ((i - shift) % 8)] + [7 - i] * 5 + [int(i in positive)] for i in range(8)]


def _support():
    return [_pool((0, 1)) for _ in range(6)] + [_pool((2, 3)) for _ in range(4)]


def _target():
    return [_pool((0, 1)) for _ in range(4)]


def _policy(gate, edit=None):
    return d.rounds.Program(dict(sample=1, gate=gate,
                                 edit=["sub", 2, "j"] if edit is None else edit))


REVERT = _policy(["ifpos", "w", -1, ["ifpos", "t", 2, 1]])


class Diagnostic(unittest.TestCase):
    def test_each_channel_partitions_gain_and_action_by_full_proposal_truth(self):
        # The two uniform proposal draws have equal mass for all 28 pairs.
        rng = Random(1300002)
        pairs = list(combinations(range(8), 2))
        seen = [pairs[Random(rng.getrandbits(64)).randrange(112 * 28) // 112]
                for _ in range(2)]
        self.assertEqual(seen, [(2, 7), (1, 2)])

        def hits(pools, first_weight):
            # These policies use only the first and sixth rank columns.
            total = 0
            for pool in pools:
                order = sorted(pool, key=lambda r: -(first_weight*r[0] + (120-first_weight)*r[5]))
                total += order[0][6] + order[1][6]
            return total

        # First-column weights for the counterfactual and actual second-stage
        # decisions, then the complete and ablated final decisions.
        cases = [
            ("e", _policy(["ifpos", "e", -1, 1]), 60, 90, 90, 105),
            ("f", _policy("f"), 60, 0, 60, 0),
            ("w", REVERT, 60, 0, 0, 60),
        ]
        for channel, program, prior, actual, full, blank in cases:
            base, target = _support(), _target()
            if channel == "e":
                base[3] = _pool((2, 3))
                # The prior selects 2,4 and its replacement selects 4,5.
                for j in (6, 7):
                    pool = _pool((0,), 4)
                    pool[0], pool[2] = pool[2], pool[0]
                    base[j] = pool
                # A 90:30 blend reads 0,2 and a 105:15 blend reads 0,1.
                for pool in target:
                    for i, row in enumerate(pool):
                        row[0], row[5], row[6] = 7-i, (7, 0, 6, 5, 4, 3, 2, 1)[i], int(i == 2)
            for group in ("harm", "other"):
                support = deepcopy(base)
                if group == "other":
                    # Change only unobserved bits, producing a tie in e and
                    # a strict advantage for the actual decision in f and w.
                    for pool, pair in zip(support[6:8], seen, strict=True):
                        for i in set(range(8)) - set(pair):
                            pool[i][6] = int(i == 5 if channel == "e" else i in (0, 1))
                with self.subTest(channel=channel, group=group):
                    audit = support[6:8]
                    self.assertEqual(hits(audit, prior) > hits(audit, actual), group == "harm")
                    gain = hits(target, full) - hits(target, blank)
                    self.assertNotEqual(gain, 0)
                    result = d.check(program, support, target, 0, 0)
                    self.assertEqual(result[channel + "_nonzero"], 1)
                    self.assertEqual(result["action_changed"], 1)
                    for c in "efw":
                        self.assertEqual(result[c + "_harm_gain"] + result[c + "_other_gain"],
                                         result[c + "_gain"])
                        for g in ("harm", "other"):
                            matched = int(c == channel and g == group)
                            self.assertEqual(result[f"{c}_{g}_gain"], matched * gain)
                            self.assertEqual(result[f"{c}_{g}_change"], matched)

    def test_different_offer_is_not_a_different_action(self):
        rule = _policy(["ifpos", "t", 2, 1],
                       ["ifpos", "w", ["sub", 3, "j"], ["sub", 2, "j"]])
        result = d.check(rule, _support(), _target(), 0, 0)
        self.assertEqual((result["w_harm"], result["offer_changed"]), (1, 1))
        self.assertEqual((result["w_harm_change"], result["w_other_change"]), (0, 0))

    def test_real_reversion_and_terminal_gain(self):
        support = _support()
        before = deepcopy(support)
        info = d.check(REVERT, support, _target(), 0, 0)
        self.assertTrue(all(type(k) is str and type(v) is int for k, v in info.items()))
        for key in ("s2_can_revert", "s2_revert", "w_nonzero", "w_harm", "w_both",
                    "action_changed", "w_action_changed", "active_changed",
                    "any_list_changed", "w_any_list_changed", "w_better"):
            self.assertEqual(info[key], 1, key)
        for key in ("s2_adopt", "s2_hold", "e_nonzero", "f_nonzero", "offer_changed",
                    "ablated_hits", "w_worse", "check_pairs_changed"):
            self.assertEqual(info[key], 0, key)
        self.assertEqual((info["hits"], info["gain"], info["w_gain"]), (8, 8, 8))
        self.assertEqual((info["lists_changed"], info["w_lists_changed"]), (4, 4))
        self.assertEqual(support, before)
        flipped = d.check(REVERT, support, [_pool((2, 3)) for _ in range(4)], 0, 0)
        self.assertEqual((flipped["w_gain"], flipped["w_worse"]), (-8, 1))
        for key in ("s2_revert", "w_nonzero", "w_harm", "action_changed", "lists_changed"):
            self.assertEqual(info[key], flipped[key])

    def test_prior_hold_and_adoption_are_separate(self):
        info = d.check(_policy("f"), _support(), _target(), 0, 0)
        self.assertEqual((info["s2_hold"], info["f_both"], info["f_gain"]), (1, 1, -8))
        self.assertEqual((info["s2_can_revert"], info["w_gain"], info["w_nonzero"]), (0, 0, 0))
        support = _support()
        # At shift four the first offer picks 0,4 and the second picks 4,5.
        support[6:8] = [_pool((0,), 4), _pool((0,), 4)]
        info = d.check(_policy(1), support, _target(), 0, 0)
        self.assertEqual((info["s2_adopt"], info["e_harm"], info["f_harm"], info["w_harm"]),
                         (1, 1, 0, 0))
        self.assertEqual(info["gain"], 0)

    def test_zero_signal_and_zero_opportunity(self):
        info = d.check(_policy(1, 0), _support(), _target(), 31, 7)
        self.assertEqual(info["s2_hold"], 1)
        for key in ("s2_can_adopt", "s2_can_revert", "f_nonzero", "f_harm",
                    "active_changed", "action_changed", "lists_changed", "gain"):
            self.assertEqual(info[key], 0, key)

    def test_snapshots_precede_audit_and_selected_bits_suffice(self):
        support, target = _support(), []
        original = deepcopy(support)
        acquire = d.rounds.acquire
        seen = []

        def restrict(program, parent, pools, split, seed, **kwargs):
            result = acquire(program, parent, pools, split, seed, **kwargs)
            session = result[0]
            seen.append((len(pools), split, seed, parent))
            for pool, reading in zip(pools, session.readings, strict=True):
                for i, row in enumerate(pool):
                    if i not in reading.request.pair:
                        row[6] = None
            if len(seen) == 4:
                support[6:8] = original[6:8]
                target.extend(_target())
            return result

        with patch.object(d.rounds, "acquire", restrict):
            info = d.check(REVERT, support, target, 0, 0)
        self.assertEqual([row[:3] for row in seen], [(3, 1, 1300000), (3, 1, 1300001),
                                                      (4, 2, 1300002), (4, 2, 1300002)])
        parent, stripped = seen[-2][3], seen[-1][3]
        self.assertEqual((parent.active, parent.earlier), (stripped.active, stripped.earlier))
        self.assertEqual(parent.last[0], "revert")
        self.assertIsNone(stripped.last)
        self.assertEqual(info["replayed_stages"], 4)
        self.assertEqual(info["w_gain"], 8)

    def test_unobserved_audit_bits_can_change_truth_without_affecting_selection(self):
        base = _support()
        acquire = d.rounds.acquire
        selected = []

        def remember(*args, **kwargs):
            result = acquire(*args, **kwargs)
            if len(args[2]) == 4 and not selected:
                selected.extend(r.request.pair for r in result[0].readings[:2])
            return result

        with patch.object(d.rounds, "acquire", remember):
            first = d.check(REVERT, base, _target(), 0, 0)
        for pool, pair in zip(base[6:8], selected, strict=True):
            for i, row in enumerate(pool):
                if i not in pair:
                    row[6] = int(i in (0, 1))
        second = d.check(REVERT, base, _target(), 0, 0)
        self.assertEqual((first["w_harm"], second["w_harm"], second["w_both"]), (1, 0, 0))
        for key in ("s2_revert", "w_nonzero", "action_changed", "hits", "ablated_hits", "w_gain"):
            self.assertEqual(first[key], second[key])

    def test_replay_and_index_checks(self):
        with patch.object(d.rounds, "replay", return_value=None):
            with self.assertRaises(ValueError):
                d.check(REVERT, _support(), _target(), 0, 0)
        for i, rep in ((-1, 0), (32, 0), (1, 8), (True, 3), (0, False)):
            with self.assertRaises(ValueError):
                d.check(REVERT, _support(), _target(), i, rep)


if __name__ == "__main__":
    unittest.main()
