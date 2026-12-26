"""Independent title and abstract screening fixtures without external data."""
import unittest

from scripts.evidence_lab.screen_scores import _midranks, scores


def uid(i):
    return f"https://openalex.org/W{i}"


def pool(n=30):
    docs = {uid(i): ("unrelated", {}) for i in range(n)}
    docs[uid(0)] = ("Alpha beta", {})
    docs[uid(1)] = ("ALPHA beta", {"gamma": [0]})
    docs[uid(2)] = ("Beta alpha", {"delta": [0]})
    docs[uid(3)] = ("gamma", {})
    docs[uid(4)] = ("delta", {})
    return docs


class ScreeningScores(unittest.TestCase):
    def test_prefix_only_and_immutable(self):
        docs = pool(39)
        known = {uid(0): 1, uid(1): 1, uid(2): 0}
        out = scores(docs, known, uid(0))
        self.assertEqual(out["prefix"], list(known))
        self.assertEqual(set(out), {"prefix", "rows", "order", "bm25"})
        self.assertEqual(len(out["prefix"]), len(docs) // 10)
        self.assertEqual(len(out["order"]), len(docs) - len(out["prefix"]))
        self.assertEqual(out["order"], sorted(set(docs) - set(known)))
        self.assertEqual(out["bm25"], [uid(1), uid(2), *out["order"]])
        self.assertEqual([r[0] for r in out["rows"]], sorted(set(docs) - set(known)))
        for r in out["rows"]:
            self.assertEqual(len(r), 7)
            self.assertTrue(all(type(x) is int and 0 <= x <= 1000 for x in r[1:]))
        for y in (0, 1):
            labels = {**dict.fromkeys(docs, y), **known}
            self.assertEqual(out, scores(dict(reversed(list(docs.items()))), labels, uid(0)))
        self.assertEqual(docs, pool(39))

    def test_feedback_changes_only_last_three_columns(self):
        docs = pool()
        def run(y):
            x = scores(docs, {uid(0): 1, uid(1): y, uid(2): 1-y}, uid(0))
            return {key: values for key, *values in x["rows"]}
        a, b = run(1), run(0)
        self.assertEqual([r[:3] for r in a.values()], [r[:3] for r in b.values()])
        for col in range(3, 6):
            self.assertGreater(a[uid(3)][col], a[uid(4)][col])
            self.assertLess(b[uid(3)][col], b[uid(4)][col])
        self.assertNotEqual(a[uid(4)][3], a[uid(4)][4])

    def test_title_only_abstract_repeats_and_raw_order(self):
        docs = {uid(i): ("unrelated", {}) for i in range(10)}
        docs[uid(0)] = ("Alpha", {"beta": [0]})
        docs[uid(1)] = ("alpha", {})
        docs[uid(2)] = ("", {"BETA": [9, 1, 7]})
        docs[uid(3)] = ("", {"Alpha-beta": [0]})
        out = scores(docs, {uid(0): 1}, uid(0))
        self.assertEqual(out["prefix"], [uid(0)])
        self.assertEqual(out["order"][:3], [uid(3), uid(1), uid(2)])
        self.assertEqual(out["bm25"][:3], [uid(3), uid(2), uid(1)])
        rows = {key: values for key, *values in out["rows"]}
        self.assertEqual(rows[uid(1)][2], 1000)
        self.assertLess(rows[uid(3)][2], 1000)
        self.assertEqual(rows[uid(1)][0], rows[uid(2)][0])
        self.assertEqual(rows[uid(1)][5], rows[uid(2)][5])
        self.assertNotEqual(rows[uid(1)][5], rows[uid(1)][4])

    def test_average_ranks_and_empty_pool_text(self):
        self.assertEqual(_midranks(dict(a=-1, b=1, c=1, d=1, e=1)),
                         dict(a=0, b=625, c=625, d=625, e=625))
        docs = {uid(i): ("", {}) for i in range(20)}
        out = scores(docs, {uid(0): 1, uid(1): 0}, uid(0))
        self.assertEqual(out["order"], sorted(set(docs) - set(out["prefix"])))
        self.assertTrue(all(r[1:] == [500] * 6 for r in out["rows"]))

    def test_invalid_prefix_labels_and_budget(self):
        for docs, labels in ((pool(9), {}), (pool(10), {uid(0): 0}), (pool(20), {uid(0): 1, uid(1): 2})):
            with self.assertRaises(ValueError):
                scores(docs, labels, uid(0))
