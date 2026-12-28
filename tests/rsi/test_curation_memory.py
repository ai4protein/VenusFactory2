from copy import deepcopy
from fractions import Fraction
from random import Random
import unittest

from agent.scientist.evidence_lab.curation_gate import Gate, features
from agent.scientist.evidence_lab.curation_memory import ApprovalMemory


class CompiledHistory(unittest.TestCase):
    def setUp(self):
        self.history = [[[30, 10, 20], [500000, 900000, 600000]],
                        [[20, 30, 10], [500000, 600000, 900000]]]

    def test_equivalence(self):
        rng = Random(139)
        def row():
            return [rng.randrange(1000001) for _ in range(3)]
        rule = Gate(dict(adopt=["sub", "x", "ea"], revert=["add", "fr", "mr"]))
        for length in (0, 1, 17, 72):
            bank = [[row(), row()] for _ in range(length)]
            compiled = ApprovalMemory(bank)
            for sample in [[1, 1, 1], [1, 0, 0], *(row() for _ in range(20))]:
                self.assertEqual(compiled.variables(sample), features(sample, bank))
                self.assertEqual(compiled.choose(rule, sample), rule.choose(sample, bank))

    def test_frozen_snapshot(self):
        original = deepcopy(self.history)
        memory = ApprovalMemory(self.history, exclude=1)
        self.assertEqual(self.history, original)
        current = [80, 1, 50]
        values = memory.variables(current)
        values["n"] = 99
        self.history.clear()
        self.assertEqual(memory.variables(current)["n"], 1)
        with self.assertRaises(AttributeError):
            memory.excluded = 2

    def test_cross_channel(self):
        for j, key in ((1, "fr"), (2, "fa")):
            sample = self.history[j-1][0]
            plain = ApprovalMemory(self.history).variables(sample)
            suppressed = ApprovalMemory(self.history, exclude=j).variables(sample)
            self.assertEqual(plain[key], Fraction(3, 10))
            self.assertEqual(suppressed[key], 0)
            self.assertEqual(suppressed["w"], j)
            rule = Gate(dict(adopt=key, revert=0))
            self.assertEqual(rule.choose(sample, self.history), 1)
            self.assertEqual(ApprovalMemory(self.history, exclude=j).choose(rule, sample), 0)

    def test_exclusion_does_not_depend_on_removed_values(self):
        for j in (1, 2):
            scrambled = deepcopy(self.history)
            for _, audit in scrambled:
                audit[j] = 1000000 - audit[j]
            original = ApprovalMemory(self.history, exclude=j)
            self.assertEqual(original, ApprovalMemory(scrambled, exclude=j))
            suffix = "a" if j==1 else "r"
            for k in range(3):
                row = [int(i!=k) for i in range(3)]
                x = features(row, self.history)
                for prefix in "mbefgu":
                    x[prefix+suffix] = Fraction()
                if k!=j:
                    self.assertEqual(x,original.variables(row))
                self.assertEqual(features(row,[]), ApprovalMemory([],exclude=j).variables(row))

    def test_validation_precedes_suppression(self):
        for j in (True, 0, 1.0, "revert", 3):
            with self.assertRaises(ValueError):
                ApprovalMemory([], exclude=j)
        with self.assertRaises(ValueError):
            ApprovalMemory([[[1, 2, 3], [1, -1, 3]]], exclude=1)
        with self.assertRaises(ValueError):
            ApprovalMemory([]).choose(None, [0, 0, 0])
