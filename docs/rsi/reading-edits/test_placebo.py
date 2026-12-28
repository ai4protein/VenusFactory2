"""Synthetic tests for the outcome-conditioned choice control."""

from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations
from pathlib import Path
from random import Random
import unittest


def _local(name):
    spec = spec_from_file_location("_local_" + name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


control = _local("placebo")
reference = _local("crosscheck")
PARENT = [120, 0, 0, 0, 0, 0]


def _pool(positives):
    return [[7 - i] + [i] * 5 + [int(i in positives)] for i in range(8)]


class TestPlacebo(unittest.TestCase):
    def test_constant_pool_consumes_a_draw(self):
        # Seed 620000 draws (2,7) on the opportunity alone. With the empty
        # pool first, the two draws instead select (2,5) and (0,5).
        opportunity = _pool([0, 7])
        update = [60, 12, 12, 12, 12, 12]
        self.assertEqual(control.observed([opportunity], PARENT), update)
        self.assertEqual(control.placebo([opportunity], PARENT, 620000), (PARENT, 1))
        self.assertEqual(control.placebo([_pool([]), opportunity], PARENT, 620000),
                         (update, 2))
        # Seed 620003 selects the original set in the second pool.
        self.assertEqual(control.placebo([_pool([]), opportunity], PARENT, 620003),
                         (update, 1))

    def test_unique_yield_and_unordered_set(self):
        pool = _pool([0, 1])
        pool[0], pool[1] = pool[1], pool[0]
        self.assertEqual(control.placebo([pool], PARENT, 620000), (PARENT, 0))

    def test_observed_matches_direct_means(self):
        # Exercise every possible pattern of hits and misses in a pool.
        generator = Random(1182)
        columns = [generator.sample(range(8), 8) for _ in range(6)]
        for mask in range(256):
            pool = [[column[i] for column in columns] + [(mask >> i) & 1]
                    for i in range(8)]
            weights = [20] * 6
            self.assertEqual(control.observed([pool], weights),
                             reference.revise([pool], weights))
        self.assertEqual(control.observed([_pool([0, 7])], [115, 1, 1, 1, 1, 1]),
                         [58, 13, 13, 12, 12, 12])
        self.assertEqual(control.observed([_pool([0, 7]), _pool([1, 2])], PARENT), PARENT)

    def test_seed_stream_and_credit(self):
        # Force a separate direct-means interpreter to use each sampled pair.
        from unittest.mock import patch

        generator = Random(31)
        history = []
        for count in [0, 2, 5, 1, 7, 6, 3, 4, 8]:
            columns = [generator.sample(range(8), 8) for _ in range(6)]
            columns.append(generator.sample([1] * count + [0] * (8 - count), 8))
            history.append([list(row) for row in zip(*columns)])
        weights = [20] * 6
        before = deepcopy(history)
        for seed in range(620000, 620032):
            random = Random(seed)
            picks = []
            changed = 0
            for pool in history:
                parent = reference.pick([row[:6] for row in pool], weights)
                hits = sum(pool[j][-1] for j in parent)
                valid = [pair for pair in combinations(range(8), 2)
                         if sum(pool[j][-1] for j in pair) == hits]
                pair = valid[random.randrange(len(valid))]
                changed += set(parent) != set(pair)
                picks.append(pair)
            with patch.object(reference, "pick", side_effect=picks):
                expected = reference.revise(history, weights)
            self.assertEqual(control.placebo(history, weights, seed), (expected, changed))
        self.assertEqual(history, before)


if __name__ == "__main__":
    unittest.main()
