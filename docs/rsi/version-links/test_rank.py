"""Synthetic checks only. Run python -B -S -m unittest test_rank."""

from itertools import permutations, product
from math import log, nextafter, sqrt
from random import Random
import unittest

if __package__:
    from . import rank
else:
    import rank


def distance_by_rows(query, doc):
    """Conventional dynamic programming reference for the bit-vector code."""
    prev = list(range(len(doc) + 1))
    for i, x in enumerate(query, 1):
        curr = [i]
        for j, y in enumerate(doc, 1):
            curr.append(min(curr[-1]+1, prev[j]+1, prev[j-1]+(x != y)))
        prev = curr
    return prev[-1]


class RankTest(unittest.TestCase):
    def test_empty_and_unknown(self):
        docs = {"blank": (), "one": ("one",)}
        idx = rank.Index(docs)
        for query, pool, k in [((), set(docs), 10), (("other",), set(docs), 10),
                               (("one",), set(), 10), (("one",), set(docs), 0),
                               (("one",), {"blank"}, 10)]:
            result = idx.top(query, pool, k)
            self.assertEqual(tuple(result), rank.METHODS)
            self.assertFalse(any(result.values()))
        for d in ({}, {"blank": ()}):
            self.assertFalse(any(rank.Index(d).top(("one",), set(d)).values()))
        self.assertFalse(idx.top(("one",), {"one"})["bigram"])

    def test_invalid_inputs_fail_closed(self):
        idx = rank.Index({"q": ("x",)})
        with self.assertRaises(ValueError):
            idx.top(("x",), {"q", "unindexed"})
        for k in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                idx.top(("x",), {"q"}, k)
        for bad in (None, ("",), ("x", None), "readable", ["x"]):
            with self.assertRaises(ValueError):
                idx.top(bad, {"q"})
            with self.assertRaises(ValueError):
                rank.Index({"q": bad})

    def test_unique_within_eligibility_and_ties(self):
        q = ("x", "y", "z")
        docs = {"zz": q, "aa": q, "ab": ("y", "x", "z")}
        idx = rank.Index(docs)
        answers = idx.top(q, set(docs))
        self.assertEqual(answers["exact"], [])
        self.assertEqual(answers, rank.Index(dict(reversed(list(docs.items())))).top(q, set(docs)))
        for method in ("bm25", "tfidf"):
            self.assertEqual([name for name, _ in answers[method]], ["aa", "ab", "zz"])
        self.assertEqual(answers["edit"], [("aa", 1.), ("zz", 1.), ("ab", 1/3)])
        self.assertEqual([name for name, _ in answers["bigram"]], ["aa", "zz"])
        only = idx.top(q, {"zz"})
        self.assertEqual(only["exact"], [("zz", 1.)])
        self.assertAlmostEqual(only["rrf"][0][1], 5 / 61)
        self.assertEqual(only["bm25"][0][1], answers["bm25"][-1][1])

    def test_token_bijection_preserves_mathematical_ties(self):
        # Each pair has the same multiset of contributions. Ordinary sequential
        # addition used to reverse the ranking for some anonymous spellings.
        for method, first, second in (("bm25", "abcc", "aabc"),
                                      ("tfidf", "abbcc", "aabbc")):
            for tokens in permutations("abc"):
                rename = dict(zip("abc", tokens))
                docs = {"zz": tuple(map(rename.get, second)),
                        "aa": tuple(map(rename.get, first))}
                result = rank.Index(docs).top(tokens, set(docs))[method]
                self.assertEqual([n for n, _ in result], ["aa", "zz"])
                self.assertEqual(result[0][1], result[1][1])
        scores = {"aa": 1.0, "zz": nextafter(1.0, 2.0)}
        self.assertEqual(rank._rank(scores, 1)[0][0], "zz")

    def test_bijections_with_repeated_queries_and_nonuniform_idf(self):
        rng = Random(14651)
        vocab = tuple("abcdefghijk")
        docs = {f"{i:02d}": ("a",) + tuple(rng.choices(vocab, k=rng.randrange(4, 36)))
                for i in range(84)}
        queries = [tuple("adadadababa"), tuple("afcddccaaz"), tuple("fkbaabef")]
        eligible = set(docs) - {"02", "31", "47", "73"}
        baseline = rank.Index(docs)
        expected = [baseline.top(q, eligible, 100) for q in queries]
        self.assertGreater(len(set(baseline._words.idf.values())), 1)
        for _ in range(8):
            names = list(vocab) + ["z"]  # Includes a query-only term.
            aliases = dict(zip(names, rng.sample(names, len(names))))
            shuffled = rng.sample(list(docs), len(docs))
            renamed = {d: tuple(aliases[t] for t in docs[d]) for d in shuffled}
            idx = rank.Index(renamed)
            for q, full in zip(queries, expected):
                for k in (1, 10, 29, 30, 31, 100):
                    actual = idx.top(tuple(aliases[t] for t in q), eligible, k)
                    self.assertEqual(actual, {m: results[:k] for m, results in full.items()})

    def test_tied_documents_across_edit_and_fusion_cutoff(self):
        for q in permutations("abc"):
            docs = {f"{i:02d}": q for i in range(29)}
            docs["zz"] = (q[0],) + q + ("y",) * 4
            docs["aa"] = q + (q[-1],) + ("x",) * 4
            result = rank.Index(docs).top(q, set(docs), 31)
            for method in ("bm25", "tfidf", "bigram"):
                boundary = result[method][29:31]
                self.assertEqual([name for name, _ in boundary], ["aa", "zz"])
                self.assertEqual(boundary[0][1], boundary[1][1])
            for method in ("edit", "rrf"):
                self.assertEqual([name for name, _ in result[method]], sorted(docs)[:30])

    def test_bm25_counts_lengths_and_positive_idf(self):
        docs = {"a": ("x", "x", "x"), "b": ("x",), "empty": ()}
        idx = rank.Index(docs)
        scores = dict(idx.top(("x", "x"), set(docs))["bm25"])
        for name, freq in (("a", 3), ("b", 1)):
            expected = 2 * log(1 + 1.5/2.5) * (freq * 2.2) / (
                freq + 1.2 * (0.25 + 0.75 * freq / (4/3)))
            self.assertAlmostEqual(scores[name], expected)
        self.assertNotIn("empty", scores)
        docs = {"a": ("x",), "b": ("x", "y")}
        common = rank.Index(docs).top(("x",), set(docs))["bm25"]
        self.assertTrue(common[0][1] > common[1][1] > 0)

    def test_smoothed_vectors_and_unseen_terms(self):
        docs = {"one": ("a", "b"), "two": ("a", "a")}
        answers = rank.Index(docs).top(("a", "b", "missing"), {"one"})
        seen, unseen = 1 + log(3/2), 1 + log(3)
        expected = sqrt((1 + seen**2)/(1 + seen**2 + unseen**2))
        self.assertAlmostEqual(answers["tfidf"][0][1], expected)
        self.assertAlmostEqual(answers["bigram"][0][1], seen / sqrt(seen**2 + unseen**2))
        self.assertEqual(answers["edit"], [("one", 2/3)])

    def test_window_is_independent_of_output_limit(self):
        docs = {f"{i:02d}": ("x", "y") for i in reversed(range(40))}
        idx = rank.Index(docs)
        q = ("x", "y")
        results = idx.top(q, set(docs), k=100)
        self.assertEqual(rank.WINDOW, 30)
        for method in ("bm25", "tfidf", "bigram"):
            self.assertEqual(len(results[method]), 40)
        for method in ("edit", "rrf"):
            self.assertEqual([n for n, _ in results[method]], sorted(docs)[:30])
        self.assertAlmostEqual(results["rrf"][29][1], 4/90)
        for k in (1, 10, 29, 30, 31, 40):
            self.assertEqual(idx.top(q, set(docs), k), {m: v[:k] for m, v in results.items()})

    def test_strong_retrieval_on_partial_overlap(self):
        # The common token alone is uninformative. Order resolves the bag tie.
        docs = {"a": ("c", "b", "a", "s"), "b": ("s", "a", "b", "c"),
                "c": ("s", "d", "e", "f"), "d": ("s", "f", "g", "h")}
        results = rank.Index(docs).top(("s", "a", "b", "new"), set(docs))
        self.assertFalse(results["exact"])
        self.assertEqual(results["bm25"][0][0], "a")
        for method in ("bigram", "edit", "rrf"):
            self.assertEqual(results[method][0][0], "b")
        self.assertAlmostEqual(results["rrf"][0][1], 2/61 + 2/62)

    def test_pair_search_reaches_outside_unigram_window(self):
        docs = {f"{i:02d}": ("d", "c", "b", "a") for i in range(40)}
        docs["zz"] = ("a", "b", "c", "d")
        results = rank.Index(docs).top(("a", "b", "c", "u"), set(docs), 50)
        for method in ("bm25", "tfidf"):
            self.assertEqual(results[method][-1][0], "zz")
        self.assertEqual(results["edit"], [("zz", .75)])
        self.assertAlmostEqual(dict(results["rrf"])["zz"], 2/61)

    def test_unit_edit_cost_without_word_size_limit(self):
        samples = [s for n in range(5) for s in product(("a", "b"), repeat=n)]
        rng = Random(731)
        samples.extend(tuple(rng.choices("abc", k=n)) for n in (63, 64, 65, 129))
        for q in samples:
            masks = rank._masks(q)
            for d in samples:
                self.assertEqual(rank._distance(masks, len(q), d), distance_by_rows(q, d))

    def test_sparse_large_index(self):
        docs = {f"{i:05d}": ("common", f"u{i}", "z") for i in range(10_000)}
        idx = rank.Index(docs)
        for i in (12, 7580, 9999):
            results = idx.top(("common", f"u{i}", "unseen"), set(docs))
            for method in rank.METHODS[1:]:
                self.assertEqual(results[method][0][0], f"{i:05d}")


if __name__ == "__main__":
    unittest.main()
