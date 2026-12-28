"""Exact values against exhaustive Session paths and closed-form examples."""
from copy import deepcopy
from fractions import Fraction as Q
from random import Random
import unittest
from unittest.mock import patch

from agent.scientist.evidence_lab import program_value
from agent.scientist.evidence_lab.active_screening import (
    BASE, PAIRS, Program, Session, Versions, draw, tickets,
)
from agent.scientist.evidence_lab.program_value import exact
from agent.scientist.evidence_lab.reading_editor import Pool


def synthetic(seed):
    rng = Random(seed)
    return [[list(row) + [rng.randrange(2)]
             for row in zip(*(rng.sample(range(8), 8) for _ in range(6)))]
            for _ in range(3)]


def contrasting():
    # The first and last columns prefer opposite ends. Mixing them equally
    # ties all rows, so the tie break favors positions zero and one.
    return [[[7 - i] + [i] * 5 + [int(i < 2)] for i in range(8)] for _ in range(3)]


def _distribution(weights):
    """One actual engine seed per pair; probabilities from the mixture law."""
    seeds = {}
    for seed in range(10000):
        pair, _ = draw(weights, seed)
        seeds.setdefault(pair, seed)
        if len(seeds) == len(PAIRS):
            break
    if set(seeds) != set(PAIRS):
        raise AssertionError("Missing a path in the reference enumeration")
    products = {pair: weights[pair[0]] * weights[pair[1]] for pair in PAIRS}
    normalizer = sum(products.values())
    return [(seeds[pair], Q(1, 4 * len(PAIRS)) + Q(3 * value, 4 * normalizer))
            for pair, value in products.items()]


def _reference(program, rows):
    """Use production draws, observations, decisions and tie breaks on all paths."""
    first, second, target = [Pool(tuple(tuple(r[:-1]) for r in pool)) for pool in rows]
    state = Versions()

    def begin(seed1, seed2):
        session = Session(program, state, proposals=1, checks=1, seed=0)
        # Replace only the seed schedule for exhaustive test coverage. Both
        # seeds are set before any request. Session and draw run unmodified.
        session._seeds = (seed1, seed2)
        req = session.request(first)
        labels = tuple(rows[0][i][-1] for i in req.pair)
        session.observe(req, labels)
        return session, sum(labels)

    result = [Q()] * 4
    seen = set()
    distributions = {}
    total = Q()
    for seed1, p1 in _distribution(tickets(program, first, state)):
        preview, _ = begin(seed1, 0)
        weights = preview.request(second).weights
        if weights not in distributions:
            distributions[weights] = _distribution(weights)
        for seed2, p2 in distributions[weights]:
            session, proposal_hits = begin(seed1, seed2)
            check = session.request(second)
            bits = tuple(rows[1][i][-1] for i in check.pair)
            session.observe(check, bits)
            end, _ = session.finish()
            seen.add(tuple(r.request.pair for r in session.readings))
            terminal = sum(rows[2][i][-1] for i in end.active.choose(target))
            counts = (proposal_hits, sum(bits), terminal, int(end.last[0] == "adopt"))
            total += p1 * p2
            for index, count in enumerate(counts):
                result[index] += p1 * p2 * count
    if len(seen) != 28 * 28 or total != 1:
        raise AssertionError("Incomplete Session enumeration")
    return tuple(result)


class ExactScreening(unittest.TestCase):
    def test_all_session_paths(self):
        # Nonuniform proposal and conditional check draws. Both the proposal
        # and the gate depend on the actual inverse-inclusion estimates.
        program = Program(dict(
            sample=["add", 1, ["add", ["mul", 6, "h"], ["add", ["mul", 8, "d"],
                    ["mul", "b", ["add", "a", ["mul", 8, "v"]]]]]],
            edit=["add", ["mul", 2, "x"], ["sub", ["add", "l", "q"], ["div", "p", "j"]]],
            gate=["sub", ["add", "g", ["mul", "v", "m"]], ["div", "c", ["add", "n", "m"]]],
        ))
        data = synthetic(15)
        before = deepcopy(data)
        values = exact(program, data)
        self.assertEqual(data, before)
        self.assertTrue(all(type(value) is Q for value in values))
        self.assertTrue(0 < values[3] < 1)
        self.assertEqual(values, _reference(program, data))

    def test_uniform_pools_ties_and_no_change(self):
        data = contrasting()
        for edit, gate, terminal, adoption in (
            (["sub", 2, "j"], 1, 2, 1),
            (["sub", 2, "j"], 0, 0, 0),
            (["sub", 2, "j"], -1, 0, 0),
            ("q", 1, 0, 0),
            (0, 1, 0, 0),
        ):
            with self.subTest(edit=edit, gate=gate):
                program = Program(dict(sample=1, edit=edit, gate=gate))
                self.assertEqual(exact(program, data), (Q(1, 2), Q(1, 2), terminal, adoption))

    def test_same_check_list_different_eligibility_and_target(self):
        data = contrasting()
        for row in data[0]:
            row[-1] = 1
        data[1] = [[i] * 6 + [0] for i in range(8)]
        # Of 28 pairs, 12 favor the first column, 12 the other five, and 4
        # give zero support. All offers agree on the second pool. Only the
        # first 12 pick the two positives on the last pool.
        program = Program(dict(sample=1, edit="x", gate=1))
        with patch.object(program_value, "_audit", wraps=program_value._audit) as audit:
            self.assertEqual(exact(program, data), (2, 0, Q(6, 7), Q(6, 7)))
            self.assertEqual(audit.call_count, 2)
        self.assertEqual(exact(Program(dict(sample=1, edit="x", gate="g")), data),
                         (2, 0, 0, 0))

    def test_terminal_data_cannot_affect_policy(self):
        data = synthetic(3)
        program = Program(BASE)
        a, b, t, adoption = exact(program, data)
        for row in data[2]:
            row[-1] = 1 - row[-1]
        self.assertEqual(exact(program, data), (a, b, 2 - t, adoption))
        data[2] = synthetic(5)[2]
        x, y, _, z = exact(program, data)
        self.assertEqual((x, y, z), (a, b, adoption))

    def test_invalid(self):
        program = Program(BASE)
        data = contrasting()
        for value in (BASE, None, object()):
            with self.assertRaises(ValueError):
                exact(value, data)
        for invalid in (None, tuple(data), data[:2], data + [data[0]],
                        [tuple(pool) for pool in data], [data[0][1:]] * 3):
            with self.assertRaises(ValueError):
                exact(program, invalid)
        row = data[0][0]
        for bad in (None, tuple(row), row[:-1], row + [0], row[:-1] + [1.0],
                    row[:-1] + [True], row[:-1] + [-1], row[:-1] + [2],
                    [True] + row[1:], [7.0] + row[1:], [8] + row[1:],
                    [6] + row[1:]):
            for pool in range(3):
                invalid = deepcopy(data)
                invalid[pool][0] = bad
                with self.assertRaises(ValueError):
                    exact(program, invalid)


if __name__ == "__main__":
    unittest.main()
