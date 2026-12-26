"""Only generated strings, integer identifiers and artificial label assignments."""
from copy import deepcopy
import json
from math import log
import unittest
from unittest.mock import patch

from scripts.evidence_lab import operator_biblio_ranking as ranking, operator_panel as previous


CODES = ("EXP", "IDA", "IPI", "IMP", "IGI")
WORDS = ("amber", "blue", "coral", "dove", "elm")


def sample():
    ids = [str(i) for i in range(1, 331)]
    titles, labels = {}, {}
    for i, pid in enumerate(ids):
        a, b = i % 5, (i//3+2) % 5
        titles[pid] = f"{WORDS[a]} {WORDS[b]} {WORDS[a]} mark {pid}"
        labels[pid] = {CODES[a], CODES[b]} if i % 3 == 1 else {CODES[a]}
    return ids[:30], [ids[30:180], ids[180:]], titles, labels


def old_fit(training, titles, labels):
    # The previous implementation estimates each column independently. Compare
    # corresponding columns using the same memberships on its own vocabulary.
    return previous._fit((titles[pid], {previous.TOPICS[CODES.index(c)] for c in labels[pid]})
                         for pid in training)


def reference_orders(old_model, titles):
    scores = [previous._scores(old_model, title) for title in titles]
    result = []
    for k in range(5):
        base = [sorted(range(25), key=lambda i: (-scores[i][k][j], i)) for j in range(8)]
        full = list(base)
        for fusion in previous.FUSIONS:
            totals = [sum(10**9//(61+base[j].index(i)) for j in fusion) for i in range(25)]
            full.append(sorted(range(25), key=lambda i: (-totals[i], i)))
        result.append([positions[:10] for positions in full])
    return result


class BibliographicRanking(unittest.TestCase):
    def test_exact_original_weights_raw_scores_and_reciprocal_ranks(self):
        training, groups, titles, labels = sample()
        old = old_fit(training, titles, labels)
        new = ranking._fit((titles[pid], labels[pid]) for pid in training)
        self.assertEqual((old.n, old.tokens), (new.n, new.tokens))
        self.assertEqual(new.words, {k: (idf, hits[:5], lift[:5]) for k, (idf, hits, lift) in old.words.items()})
        self.assertEqual(new.bigrams, {k: weights[:5] for k, weights in old.bigrams.items()})
        self.assertEqual(new.trigrams, {k: weights[:5] for k, weights in old.trigrams.items()})
        pool = [titles[p] for p in groups[0][:100]]
        for title in pool+["amber amber amber elm", "mark", "q", "unknown coral blue amber"]:
            self.assertEqual(ranking._scores(new, title), previous._scores(old, title)[:5])
        self.assertEqual(ranking._top_ten(new, pool), previous._top_ten(old, pool)[:5])
        self.assertEqual((previous.POOL, len(previous.TOPICS)), (100, 10))
        self.assertEqual(ranking.METHODS, previous.METHODS)

    def test_two_groups_full_reference_using_original_scores_and_25_document_fusion(self):
        data = sample()
        saved = deepcopy(data)
        training, groups, titles, labels = data
        old = old_fit(training, titles, labels)
        actual = ranking.rank(*data)
        self.assertEqual(data, saved)
        self.assertEqual(actual, json.loads(json.dumps(actual, allow_nan=False)))
        self.assertEqual(ranking.CODES, CODES)
        expected = []
        for number, group in enumerate(groups, 1):
            reviews = [[] for _ in range(10)]
            for i in range(6):
                ids = group[25*i:25*(i+1)]
                heads = reference_orders(old, [titles[p] for p in ids])
                for j, code in enumerate(CODES):
                    query = (i//3)*5+j
                    reviews[query].append([sum(1000 for p in order if code in labels[ids[p]])
                                           for order in heads[j]])
            expected.append(dict(topic=number, reviews=reviews))
        self.assertEqual(actual, expected)
        self.assertEqual(actual, ranking.rank(training[::-1], groups, titles, labels))

    def test_empty_code_sets_keep_background_and_unused_lookup_entries_have_no_effect(self):
        examples = [("alpha red", {"EXP"}), ("alpha red", {"EXP"}), ("beta", set()), ("beta", set())]
        model = ranking._fit(examples)
        self.assertEqual((model.n, model.tokens), (4, 6))
        idf = round(10**6*log(5/3))
        lift = round(10**6*log(4/3))
        self.assertEqual(model.words["alpha"], (idf, (2, 0, 0, 0, 0), (lift, 0, 0, 0, 0)))
        self.assertEqual(model.words["beta"][2][0], round(10**6*log(2/3)))
        training, groups, titles, labels = sample()
        for pid in training+groups[1]:
            labels[pid] = set()
        before = ranking.rank(training, groups, titles, labels)
        self.assertEqual(before[1]["reviews"], [[[0]*16]*3]*10)
        titles["900"] = titles["1"]
        labels["900"] = set(CODES)
        self.assertEqual(before, ranking.rank(training, groups, titles, labels))

    def test_exact_tie_order_split_boundary_and_final_pool(self):
        training, groups, titles, labels = sample()
        group = groups[-1]
        for pid in training+group:
            labels[pid] = set()
        for index in (0, 9, 10, 74, 75, 84, 85, 134, 149):
            labels[group[index]] = {"EXP", "IGI"}
        output = ranking.rank(training, [group], titles, labels)[0]["reviews"]
        self.assertEqual(output[0], [[2000]*16, [0]*16, [0]*16])
        self.assertEqual(output[4], output[0])
        self.assertEqual(output[5], [[2000]*16, [0]*16, [1000]*16])
        self.assertEqual(output[9], output[5])
        for i in (1, 2, 3, 6, 7, 8):
            self.assertEqual(output[i], [[0]*16]*3)

    def test_no_pool_labels_before_ranking(self):
        training, groups, titles, labels = sample()
        available = set(training)
        seen = []
        original = ranking._top_ten

        class Guarded(dict):
            def __getitem__(self, pid):
                if pid not in available:
                    raise AssertionError("Read a future label")
                return super().__getitem__(pid)

        def audited(model, pool):
            result = original(model, pool)
            seen.append(len(pool))
            available.update(title.split()[-1] for title in pool)
            return result

        with patch.object(ranking, "_top_ten", side_effect=audited):
            ranking.rank(training, groups, titles, Guarded(labels))
        self.assertEqual(seen, [25]*12)

    def test_no_reused_ids_aliases_or_silent_partial_groups(self):
        training, groups, titles, labels = sample()
        for train, held in (([], groups), (training, []), (training+training[:1], groups),
                            (training+[groups[0][7]], groups), (training, groups+[groups[0]]),
                            (training, [groups[0][:-1]]), (training, [groups[0]+["9876"]]),
                            (training, [groups[0][:-1]+groups[0][:1]]), (["01"], groups)):
            with self.assertRaises(ValueError):
                ranking.rank(train, held, titles, labels)
        for bad in ("", "UPPER", titles["2"], titles[groups[1][0]]):
            with self.assertRaises(ValueError):
                ranking.rank(training, groups, dict(titles, **{groups[0][0]: bad}), labels)
        for bad in ({"other"}, ["EXP"], None):
            with self.assertRaises(ValueError):
                ranking.rank(training, groups, titles, {**labels, groups[0][0]: bad})
        del labels[groups[1][-1]]
        with self.assertRaisesRegex(ValueError, "Missing publication label"):
            ranking.rank(training, groups, titles, labels)


if __name__ == "__main__":
    unittest.main()
