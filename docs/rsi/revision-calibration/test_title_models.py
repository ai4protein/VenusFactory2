"""Synthetic checks for projection and four fixed offline title rankings."""
from copy import deepcopy
from hashlib import sha256
from math import exp, log, sqrt
from random import Random
import unittest

from title_models import fit, project


def ids(*tokens):
    return sorted({int(sha256(token.encode("ascii")).hexdigest()[:8], 16) for token in tokens})


def dense_reference(samples):
    """Explicitly shrink every coordinate on each example, including zeros."""
    terms = sorted({k for row, _ in samples for k in row[0]})
    weights = [0.0] * len(terms)
    intercept = 0.0
    t = 0
    for epoch in range(5):
        order = sorted((sha256(("%d:%d" % (epoch, i)).encode()).hexdigest(), i)
                       for i in range(len(samples)))
        for _, i in order:
            row, label = samples[i]
            size = sqrt(len(row[0])) or 1
            x = [float(k in row[0]) / size for k in terms]
            margin = intercept + sum(a * b for a, b in zip(x, weights))
            error = label - 1 / (1 + exp(-margin))
            eta = 0.2 / sqrt(1 + t / 1000)
            weights = [w + eta * (error * a - 0.001 * w) for a, w in zip(x, weights)]
            intercept += eta * error
            t += 1
    return dict(zip(terms, weights)), intercept


class FixedModels(unittest.TestCase):
    def test_normalization_binary_channels_and_word_order(self):
        expected = [ids("ab", "1"), ids("ab 1", "1 ab"),
                    ids("ab ", "b 1", " 1 ", "1 a", " ab")]
        self.assertEqual(project(" AB-1\tAb..1! "), expected)
        self.assertEqual(project("ab 1 ab 1"), expected)
        self.assertEqual(project("a b")[0], project("b a")[0])
        self.assertNotEqual(project("a b")[1], project("b a")[1])
        self.assertEqual(project(" 9!"), [ids("9"), [], []])
        self.assertEqual(project("aaaa"), [ids("aaaa"), [], ids("aaa")])
        self.assertEqual(project("!!!\u03b1"), [[], [], []])
        for value in (None, b"", 42):
            with self.assertRaises(ValueError):
                project(value)

    def test_smoothing_counts_training_documents_not_occurrences(self):
        samples = [(project("stone stone"), 1), (project("stone"), 1),
                   (project("wood"), 0), (project("stone"), 0), (project(""), 0)]
        model = fit(samples)
        stone, wood = ids("stone")[0], ids("wood")[0]
        # 2 / 2 vs 1 / 3 for stone. 0 / 2 vs 1 / 3 for wood.
        self.assertAlmostEqual(model.odds[0][stone], log(9 / 2))
        self.assertAlmostEqual(model.odds[0][wood], log(1 / 2))
        self.assertAlmostEqual(model.odds[1][ids("stone stone")[0]], log(4))
        self.assertNotIn(ids("sand")[0], model.odds[0])

    def test_exact_channel_order_direction_and_stable_ties(self):
        model = fit([([[1], [2], [3]], 1), ([[4], [5], [6]], 0)])
        pool = [
            [[4], [5], [6]], [[], [], []], [[1], [], []], [[], [2], []],
            [[], [], [3]], [[1], [2], [3]], [[10], [11], [12]], [[], [], []],
        ]
        expected = [
            [2, 5, 1, 3, 4, 6, 7, 0], [3, 5, 1, 2, 4, 6, 7, 0],
            [4, 5, 1, 2, 3, 6, 7, 0], [2, 5, 1, 3, 4, 6, 7, 0],
        ]
        self.assertEqual(model.rank(pool), expected)
        self.assertEqual(model.rank([pool[0]] * 8), [list(range(8))] * 4)

    def test_sparse_logistic_matches_explicit_dense_updates(self):
        rng = Random(812)
        samples = [([sorted(rng.sample(range(13), rng.randrange(6))), [], []], rng.randrange(2))
                   for _ in range(250)]
        model = fit(samples)
        weights, intercept = dense_reference(samples)
        self.assertEqual(model.words.keys(), weights.keys())
        for key in weights:
            self.assertAlmostEqual(model.words[key], weights[key], places=12)
        self.assertAlmostEqual(model.intercept, intercept, places=12)

    def test_fit_only_and_reproducible(self):
        samples = [(project("river stone"), 1), (project("sand bank"), 0),
                   (project(""), 1), (project("green valley"), 1)]
        pool = [project(x) for x in ("sand", "unseen", "", "green", "river", "valley", "bank", "stone")]
        before = deepcopy((samples, pool))
        model = fit(samples)
        result = model.rank(pool)
        self.assertEqual(fit(samples).rank(pool), result)
        self.assertEqual((samples, pool), before)
        self.assertEqual(len(result), 4)
        self.assertTrue(all(sorted(r) == list(range(8)) for r in result))
        self.assertNotIn(ids("unseen")[0], model.words)
        samples[0][0][0].clear()
        samples.clear()
        model.rank([project("different")] * 8)
        self.assertEqual(model.rank(pool), result)
        with self.assertRaises(TypeError):
            model.words[1] = 0
        with self.assertRaises(TypeError):
            model.odds[0][1] = 0

    def test_empty_vocabulary_and_single_class(self):
        empty = project("")
        for label in (0, 1):
            model = fit([(empty, label)])
            self.assertEqual(model.rank([empty] * 8), [list(range(8))] * 4)
            self.assertEqual(len(fit([(project("x"), label)]).rank([empty] * 8)), 4)

    def test_bad_labels_and_no_labels_in_ranking(self):
        row = project("sample")
        for label in (-1, 2, True, False, 0.0, 1.0, None, "1"):
            with self.assertRaises(ValueError):
                fit([(row, label)])
        for bad in ([], None, [(row,)], [[row, 1]], ((row, 1),)):
            with self.assertRaises(ValueError):
                fit(bad)
        model = fit([(row, 1)])
        for bad in (None, [row] * 7, [row] * 9, (row,) * 8, [(row, 1)] * 8):
            with self.assertRaises(ValueError):
                model.rank(bad)

    def test_bad_feature_ids_and_shape(self):
        valid = [[0, 2**32 - 1], [], []]
        model = fit([(valid, 0)])
        for bad in (None, [], tuple(valid), valid + [0], [(), [], []],
                    [[1, 1], [], []], [[2, 1], [], []], [[], [False], []],
                    [[], [2**32], []], [[], [], [-1]], [[3.0], [], []]):
            with self.assertRaises(ValueError):
                fit([(bad, 1)])
            with self.assertRaises(ValueError):
                model.rank([valid] * 7 + [bad])


if __name__ == "__main__":
    unittest.main()
