import random
import unittest
import sys
from pathlib import Path

import crosscheck
sys.path.insert(0, str(Path(__file__).resolve().parents[3]/"src"))
from agent.scientist.evidence_lab.reading_editor import Pool, Rule, correct, summarize


class Independent(unittest.TestCase):
    def test_random_histories(self):
        rng = random.Random(819)
        for _ in range(100):
            marks = sorted(rng.randrange(121) for j in range(5))
            weights = [b-a for a,b in zip([0]+marks, marks+[120])]
            parent = Rule(tuple(weights))
            raw, actual = [], []
            for i in range(rng.randrange(1, 11)):
                matrix = list(zip(*(rng.sample(range(8), 8) for j in range(6))))
                binary = tuple(rng.randrange(2) for j in range(8))
                raw.append([list(row)+[b] for row,b in zip(matrix, binary)])
                d = parent.commit(Pool(tuple(matrix)))
                self.assertEqual(list(d.selected), crosscheck.pick(matrix, weights))
                actual.append(d.reveal(binary))
            self.assertEqual(list(correct(parent, summarize(parent, actual)).weights),
                             crosscheck.revise(raw, weights))
            seed = rng.getrandbits(24)
            shuffler = random.Random(seed)
            assigned = [a.shuffle(shuffler) for a in actual]
            self.assertEqual(list(correct(parent, summarize(parent, assigned)).weights),
                             crosscheck.revise(raw, weights, "permuted", seed))
