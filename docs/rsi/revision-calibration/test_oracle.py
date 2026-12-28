"""Hand calculations and synthetic cross-checks for the standalone oracle."""

from dataclasses import asdict
import json
from pathlib import Path
from random import Random
import sys
import unittest

import oracle

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
try:
    from agent.scientist.evidence_lab.revision_calibration import Program, choose
finally:
    sys.path.pop(0)


RANKS = [list(map(int, order)) for order in
         ("01234567", "23014567", "45230167", "23670145")]
FEEDBACK = [RANKS, [1, 0, 0, 0, 1, 1, 0, 0]]
CHECK = [RANKS, [1, 1, 1, 0, 0, 0, 0, 0]]
MANUAL = dict(action="accept", current=[4, 5], previous=[0, 1],
              proposal=[2, 3], weights=[0, 1, 0, 0],
              evidence=[[-2, 1, 2, 2, 2, 0, 1], [-1, 2, 2, 0, 0, 1, 1]])


def _program(rng, variables, depth=3):
    if depth == 0 or rng.random() < 0.32:
        return rng.choice([*variables, -8, -1.5, 0, 0.000001, 0.5, 1, 1.25, 8])
    op = rng.choice(("add", "sub", "mul", "div", "abs", "ifpos", "min", "max"))
    arity = {"abs": 1, "ifpos": 3}.get(op, 2)
    return [op, *(_program(rng, variables, depth - 1) for _ in range(arity))]


class TestOracle(unittest.TestCase):
    def test_hand_computed_gate(self):
        for gate, action in [(1, "accept"), (0, "retain"), ("v", "rollback"),
                             (["sub", "a", 0.75], "retain"),
                             (["sub", "a", 0.49], "accept")]:
            self.assertIsNone(oracle.check(dict(mix="b", gate=gate), FEEDBACK, CHECK,
                                           RANKS, dict(MANUAL, action=action)))

    def test_checks_each_field_and_pair_order(self):
        bad = dict(action="retain", current=[5, 4], previous=None, proposal=[3, 2],
                   weights=[False, 1, 0, 0], evidence=list(reversed(MANUAL["evidence"])))
        for name, value in bad.items():
            with self.subTest(field=name), self.assertRaises(ValueError):
                oracle.check(dict(mix="b", gate=1), FEEDBACK, CHECK, RANKS,
                             dict(MANUAL, **{name: value}))

    def test_unavailable_and_zero(self):
        empty = dict(action="retain", current=[0, 1], previous=None,
                     proposal=None, weights=[0] * 4, evidence=[None, None])
        oracle.check(dict(mix=0, gate=1), [RANKS, [0] * 8], CHECK, RANKS, empty)
        for mix, weights in [("c", [0, 0, 1, 0]), ("w", [1, 0, 0, 0]), (0, [0] * 4)]:
            expected = dict(MANUAL, proposal=None, action="rollback", weights=weights,
                            evidence=[None, MANUAL["evidence"][1]])
            oracle.check(dict(mix=mix, gate=1), FEEDBACK, CHECK, RANKS, expected)

    def test_eligible_blend_and_ties(self):
        code = dict(mix=["add", "w", "c"], gate=1)
        choice = choose(Program(code), FEEDBACK, CHECK, RANKS)
        self.assertEqual(choice.proposal, (0, 2))
        oracle.check(code, FEEDBACK, CHECK, RANKS, choice)
        equal = [list(range(8))] * 4
        empty = [equal, [0] * 8]
        oracle.check(dict(mix=0.5, gate=1), empty, empty, equal,
                     dict(action="accept", current=[0, 1], previous=None,
                          proposal=[0, 1], weights=[1] * 4,
                          evidence=[[0, 0, 0, 0, 0, 0, 0], None]))

    def test_boundary_arithmetic_and_cache(self):
        for mix, expected in [(1, (1,) * 4), ("a", (1, 1, 1, 1)), (0, (0,) * 4),
                              ("x", (1, 0, 2, 0)), (0.499999, (0,) * 4),
                              (["div", 1, 0.000001], (16,) * 4),
                              (["div", 1, ["div", 0.000001, 2]], (0,) * 4),
                              (["div", ["mul", 8, 8], 4], (8,) * 4),
                              (["ifpos", 0, 1, 2], (2,) * 4)]:
            code = dict(mix=mix, gate="v")
            choice = choose(Program(code), FEEDBACK, CHECK, RANKS)
            self.assertEqual(choice.weights, expected)
            oracle.check(code, FEEDBACK, CHECK, RANKS, choice)

    def test_randomized_comparison(self):
        rng = Random(92117)
        for _ in range(500):
            ranks = [[rng.sample(range(8), 8) for _ in range(4)] for _ in range(3)]
            a, b = [[r, rng.choices((0, 1), k=8)] for r in ranks[:2]]
            program = Program(dict(mix=_program(rng, "xaiwbcl"),
                                   gate=_program(rng, "uvdalrs")))
            outcome = choose(program, a, b, ranks[2])
            observed = json.loads(json.dumps(asdict(outcome)))
            oracle.check(program.export(), a, b, ranks[2], observed)


if __name__ == "__main__":
    unittest.main()
