"""Include errors with ties, dominated alternatives and uninformative review."""
from collections import Counter
from itertools import product
import unittest

import alternative_audit as d
from test_sealed_routes import random_trial
from sealed_routes import Block, p


LABELS = {"optimal", "missed", "bad_install", "bad_return", "inferior_install", "inferior_return"}


class Errors(unittest.TestCase):
    def test_disjoint(self):
        total, seen = 0, Counter()
        for triple in product(range(3), (0, 1, 2, None), (0, 1, 2, None)):
            best = max(x for x in triple if x is not None)
            for i in range(3):
                if triple[i] is not None:
                    s, loss, gain = d.grade(i, triple)
                    self.assertEqual(best, loss + gain + triple[0])
                    self.assertEqual(loss == 0, s == "optimal")
                    self.assertEqual(gain < 0, s.startswith("bad_"))
                    self.assertEqual(i == 0 and gain < best - triple[0], s == "missed")
                    self.assertEqual(i > 0 and loss > 0 and gain >= 0, s.startswith("inferior_"))
                    self.assertEqual(d.common(seen, i, triple), s)
                    total += 1
        self.assertEqual(total, sum(seen[k] for k in LABELS))
        self.assertTrue(all(seen[k] > 0 for k in LABELS))

    def test_ties_and_shadow_votes(self):
        row = Counter()
        d.common(row, 2, (1, 1, 1), (0, 0, 1))
        d.common(row, 0, (1, None, None), (1, None, None))
        d.common(row, 2, (2, None, 1), (0, None, 2))
        self.assertEqual((row["different_vote_flat_hits"], row["equal"]), (1, 1))
        self.assertEqual(row["changed_action"], 2)
        self.assertEqual(row["changed_hits"], 1)
        self.assertEqual(row["agree_pairs"], 1)
        self.assertEqual(row["vote_pairs"], 4)
        self.assertEqual(row["no_alternative"], 1)
        self.assertEqual(row["bad_return"], 1)
        self.assertEqual(row["shortfall"], 1)

    def test_accounting(self):
        model, example, menus = random_trial()
        history = model.evaluate(menus, example.support, example.target.document)
        result = d.Counts()
        result.before(history)
        before = result.export(True)
        self.assertEqual(sum(result.boundary.values()), 3)
        self.assertEqual(len(result.stability), 3 * 3 * 6 * 3 * 5)
        self.assertEqual(len(result.decisions), 0)
        for (key, arm, g, m, t), tally in result.stability.items():
            if g == 1:
                self.assertEqual(tally["same_action"], tally["n"])
                self.assertEqual(tally["same_list"], tally["n"])
            if key == "S" and t == 1:
                self.assertEqual(tally["same_ranker"], 1)
        result.after(history, example.target.mask)
        self.assertEqual(before, result.export(True))
        self.assertEqual(sum(result.phases.values()), 3 * 9)
        count = sum(c["n"] for c in result.decisions.values())
        self.assertEqual(count, 3 * 2 * (9 + 3 * 6 * (4 + 5 + 5)))
        pairs = sum(c["n"] for c in result.transitions.values())
        self.assertEqual(pairs, 3 * 2 * 3 * 6 * (4 + 5 + 5))
        for row in result.decisions.values():
            self.assertEqual(row["n"], sum(row[x] for x in LABELS))
            self.assertEqual(row["n"], row["keep"] + row["install"] + row["return"])
        self.assertEqual(set(result.export(False)), {"decisions", "transitions", "phases"})

    def test_empty_choices(self):
        model, example, _ = random_trial()
        traces = model.evaluate(Block(((p.INITIAL, None, None, None, None, None),) * 3),
                                example.support, example.target.document)
        total = d.Counts()
        total.before(traces)
        total.after(traces, 0)
        for key, row in total.transitions.items():
            self.assertEqual(key[-2:], ("optimal", "optimal"))
            self.assertEqual(row["identical_menu"], row["n"])
        for row in total.decisions.values():
            self.assertEqual(row["optimal"], row["n"])
            self.assertEqual(row["no_alternative"], row["n"])
            self.assertEqual(row["equal"], 0)
