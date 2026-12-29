"""Independent arithmetic cross-checks with invented title fields only."""

from pathlib import Path
import random
import unittest

import journal_blind as b
import scale_features as f
import journal_review as r


class Review(unittest.TestCase):
    def test_axes(self):
        for n in (628, 661, 820):
            table = r.dataset(n)
            self.assertEqual(len(table), 6)
            for phase in f.STAGES:
                self.assertEqual(table[phase], f.addresses(n, phase))

    def test_numerical_equivalence(self):
        generator = random.Random(338)
        words = "apple pieces cheese moon light trays sky sky glass manual notices reviews canaries birds plates home news".split()
        for _ in range(12):

            def many(n):
                return generator.choices(words, k=n)

            records = [(many(generator.randint(3, 60)), (many(26), many(12))) for j in range(12)]
            order = generator.sample(range(12), 12)
            rows = [records[k][0] for k in order]
            for i, values in enumerate(f.score(records, order, 1)):
                self.assertEqual(r.reference(rows, *records[i][1]), list(map(list, values)))

    def test_empty_query_side(self):
        rec = [(["home", "news", "stories"], ([], ["x"] * 6)) for j in range(12)]
        x = f.score(rec, list(range(12)), 0)
        v = r.reference([row[0] for row in rec], [], ["x"] * 6)
        self.assertEqual(v, list(map(list, x[0])))

    def test_counts(self):
        n = 661
        expected = dict(early=6464, teacher=1536, support=2028, extra=137, test=548, unused=524)
        self.assertEqual({k: len(v) for k, v in r.dataset(n).items()}, expected)
        self.assertEqual(sum(expected.values()), 11237)
        self.assertEqual(n * 17 * 12 * 12, 1618128)

    def test_protected_names(self):
        self.assertTrue(b.LOCK.is_relative_to(Path(__file__).resolve().parent))
        self.assertNotEqual(b.SUMMARY, r.REPORT)
        self.assertFalse(r.REPORT.is_relative_to(b.PRIVATE))


if __name__ == "__main__":
    unittest.main()
