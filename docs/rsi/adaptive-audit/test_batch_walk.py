"""Cross-check every field, every action and the timing of the two implementations."""
import itertools
import random
import unittest

import batch_walk as b
import rank_data as d
import reference_walk as s
from test_reference_walk import path, questions, revised

np, p = d.np, d.p


def random_rule(seed):
    gen = random.Random(seed)
    terms = {}
    for name, letters in p.NAMES.items():
        choices = list(letters)+["".join(sorted(pair))
                                 for pair in itertools.combinations_with_replacement(letters, 2)]
        if name != "rank":
            choices += [""]
        selected = gen.sample(choices, 16)
        terms[name] = " ".join(str(gen.randint(-999, 999) or 1) + v for v in selected)
    return p.Rule.parse(terms)


def verify(ref, bank, namespace, trials, choices, common, current):
    expected = []
    for j in range(bank.n):
        history = s.simulate(ref, bank, namespace, j, trials, choices, common, current)
        expected.append([v.step for v in history])
    stage = b.Stage(ref, bank, namespace)
    actual = stage.run(trials, choices, common, current)
    np.testing.assert_array_equal(actual, expected)
    return actual


class IndependentWalk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = d.Reference(questions(500, 6))
        cls.small = d.Support(questions(257, 4, 7))
        cls.full = d.Support(questions(191, 8))

    def test_controls(self):
        for common, gate in itertools.product((True, False),
                ("self", "start", "accept", "keep", "audit", "prior", "no_return")):
            with self.subTest(common=common, gate=gate):
                verify(self.ref, self.full, "evaluate", path(), s.Condition(gate=gate), common, None)

    def test_controller_and_schedules(self):
        trials = [random_rule(i+919) for i in range(5)]
        for probe, memory in itertools.product(("learned", "first", "fixed"), ("empty", "aligned", "shift")):
            choices = s.Condition(probe, memory)
            with self.subTest(probe=probe, memory=memory):
                verify(self.ref, self.small, "wave2", trials, choices, False, None)
                for k in (0, 1, 3, 5):
                    verify(self.ref, self.small, "wave2", trials, choices, True, k)

    def test_rejection_and_restoration(self):
        accept = revised(rank="11b", install="1", restore="10")
        copy = revised(rank="11b", install="1", restore="10")
        trials = [accept, copy, None, revised(rank="1a"), accept]
        for offers in (trials, [None]*5, [p.INITIAL, None, p.INITIAL], [None]):
            verify(self.ref, self.full, "wave1", offers, s.Condition(), False, None)
        restored = verify(self.ref, self.full, "wave3", trials, s.Condition(), False, None)
        for rows in restored:
            for i, row in enumerate(rows[:-1]):
                if row[8] == 2:
                    self.assertEqual(rows[i+1, 0], row[3])

    def test_scaling_agrees(self):
        for d0 in (1, 3, 12, 72, 2000, 27720, 100000000):
            inputs = [int(k*d0/2000) for k in range(-2400, 2401, 5)]
            expected = [p.scaled(k, d0) for k in inputs]
            np.testing.assert_array_equal(b.scale(np.array(inputs, dtype=np.int64), d0), expected)

    def test_arbitrary_history(self):
        for i in range(10):
            trials = [random_rule(6000+10*i+j) if (i+j)%5 else None for j in range(5)]
            verify(self.ref, self.full, "wave4", trials, s.Condition(), False, None)
            verify(self.ref, self.full, "evaluate", trials, s.Condition(delayed="shift"), True, 5)


if __name__ == "__main__":
    unittest.main()
