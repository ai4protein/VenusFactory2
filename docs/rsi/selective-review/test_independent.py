"""Hand-computed selective histories and independent checks of draw integrity."""

from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations
from pathlib import Path
from random import Random
import unittest


_spec = spec_from_file_location("_local_selective", Path(__file__).with_name("independent.py"))
ref = module_from_spec(_spec)
_spec.loader.exec_module(ref)

CURRENT = [120, 0, 0, 0, 0, 0]
OLD = [0, 120, 0, 0, 0, 0]
MATRIX = [[i] + [7-i] * 5 for i in range(8)]
MIXED = [60, 12, 12, 12, 12, 12]
RULE = dict(sample=1, edit="x", gate="g")


def _row(bits=(1, 0), tickets=None):
    return [MATRIX, tickets or [1] * 8, 0, [0, 7], list(bits)]


def _draw(tickets, seed):
    pairs = list(combinations(range(8), 2))
    z = sum(tickets[i] * tickets[j] for i, j in pairs)
    u = Random(seed).randrange(112 * z)
    cumulative = 0
    for i, j in pairs:
        cumulative += z + 84 * tickets[i] * tickets[j]
        if cumulative > u:
            return [i, j]


class TestIndependent(unittest.TestCase):
    def test_new_offer_and_gate_only_override(self):
        # b is +2 and -2. The first column scores -2, the rest score +2.
        # The blend ties all rows and changes the list from 6,7 to 0,1.
        history = [_row(), _row()]
        before = deepcopy(history)
        self.assertEqual(ref.one(RULE, CURRENT, [], None, history, 1), (MIXED, "adopt"))
        self.assertEqual(ref.one(RULE, CURRENT, [], None, history, 1,
                                 gate={"gate": ["sub", "g", 4]}), (MIXED, "hold"))
        self.assertEqual(ref.one(dict(RULE, edit="l"), CURRENT, [], None, history, 1),
                         (MIXED, "adopt"))
        self.assertEqual(history, before)

    def test_predecessor_ties_and_copy_exclusion(self):
        def run(stack, edit="x", gate="g"):
            return ref.one(dict(RULE, edit=edit, gate=gate), CURRENT, stack, None,
                           [_row(), _row()], 1)

        self.assertEqual(run([OLD]), (MIXED, "adopt"))
        self.assertEqual(run([OLD], gate=["sub", "g", "z"]), (MIXED, "hold"))
        self.assertEqual(run([OLD], gate=["add", "g", "t"]), (MIXED, "revert"))
        self.assertEqual(run([OLD, MIXED]), (MIXED, "revert"))
        self.assertEqual(run([], "q", 1), (CURRENT, "hold"))
        self.assertEqual(run([], "p", 1), (CURRENT, "hold"))
        self.assertEqual(run([OLD], "p", 1), ([60, 60, 0, 0, 0, 0], "adopt"))

    def test_delayed_errors_and_proposal_boundary(self):
        for prior, name in (("adopt", "e"), ("hold", "f"), ("revert", "w")):
            last = [prior, CURRENT, OLD] if prior == "hold" else [prior, OLD, CURRENT]
            rule = dict(RULE, edit=["ifpos", ["sub", name, 3], "l", 0],
                        gate=["sub", name, 3])
            result = ref.one(rule, CURRENT, [], last, [_row(), _row((0, 1))], 1)
            self.assertEqual(result, (MIXED, "adopt"))
            # The positive part is applied to a mean, not to individual rows.
            result = ref.one(rule, CURRENT, [], last, [_row(), _row((0, 1)), _row()], 2)
            self.assertEqual(result, (CURRENT, "hold"))

    def test_check_fields_and_recorded_tickets(self):
        # Two opposite gains. g=0, c=4, m=4, n=2, v=1, t=z=0.
        history = [_row(), _row(), _row((0, 1))]
        combined = ["add", ["add", "m", "v"], ["add", "c", "n"]]
        for threshold, expected in [(10.5, "adopt"), (11, "hold")]:
            gate = {"gate": ["sub", combined, threshold]}
            self.assertEqual(ref.one(RULE, CURRENT, [], None, history, 1, gate),
                             (MIXED, expected))
        gate = {"gate": ["sub", "g", 3]}
        # Oversampling both endpoints makes the same observed contrast smaller.
        replay = [_row(), _row(tickets=[16] + [1]*6 + [16])]
        self.assertEqual(ref.one(RULE, CURRENT, [], None, replay, 1, gate), (MIXED, "hold"))

    def test_expression_rounding(self):
        # Half a millionth rounds to even zero. One and a half rounds to two.
        half = ["div", 0.000001, 2]
        expr = ["ifpos", ["sub", "j", 1], ["div", 0.000003, 2], half]
        rule = dict(RULE, edit=expr, gate=["sub", ["mul", 8, 8], ["mul", 4, 8]])
        self.assertEqual(ref.one(rule, CURRENT, [], None, [_row(), _row()], 1),
                         (MIXED, "hold"))
        rule["gate"] = ["div", 1, half]
        self.assertEqual(ref.one(rule, CURRENT, [], None, [_row(), _row()], 1)[1], "hold")
        rule["gate"] = ["div", -0.000001, -0.000001]
        self.assertEqual(ref.one(rule, CURRENT, [], None, [_row(), _row()], 1)[1], "adopt")

    def test_sampler_both_phases(self):
        sampler = {"sample": ["add", 1.9, ["add", ["mul", 2, "b"], ["mul", 8, "d"]]]}
        history = []
        for seed, tickets in enumerate(([9, 9, 1, 1, 1, 1, 9, 9],
                                        [16, 16, 3, 3, 3, 3, 16, 16])):
            history.append([MATRIX, tickets, seed, _draw(tickets, seed), [1, 0]])
        self.assertIsNone(ref.validate_sampler(sampler, CURRENT, [OLD], history, 1, MIXED))
        for index, changed in [(1, [1]*8), (2, -1), (3, history[1][3][::-1])]:
            faulty = deepcopy(history)
            faulty[1][index] = changed
            with self.assertRaises(ValueError):
                ref.validate_sampler(sampler, CURRENT, [OLD], faulty, 1, MIXED)

    def test_sampler_rank_summaries(self):
        sampler = {"sample": ["add", ["mul", 6, "u"], ["mul", 7, "v"]]}
        tickets = [12, 10, 3, 1, 1, 3, 6, 8]
        row = [MATRIX, tickets, 44, _draw(tickets, 44), [1, 0]]
        self.assertIsNone(ref.validate_sampler(sampler, CURRENT, [], [row, row], 1, MIXED))


if __name__ == "__main__":
    unittest.main()
