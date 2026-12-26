"""Synthetic title, pool and aggregation checks. No live ratings or requests."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import relish_corpus as corpus


def record(seed, ids, *, high=(), partial=()):
    return dict(pmid=str(seed), response=dict(relevant=list(high), partial=list(partial),
                irrelevant=[x for x in ids if x not in high and x not in partial]))


def dataset(n=20):
    ids = list(range(200, 200+n))
    return [record(42, ids, high=[200], partial=[201])], {
        "42": "An Enzyme Study", **{str(i): f"Study number {i}" for i in ids}}


def panel(rows, titles, excluded=()):
    return corpus._panel(rows, titles, set(excluded), score=True)


class RankingTests(unittest.TestCase):
    def test_first_three_reproduce_prior_methods(self):
        for q, ts in [("aaa bbb bbb", ["bbb aaa", "aaa", "bb", "ccc", "aaa aaa bbb", "bbb bbb"]),
                      ("a", ["b", "a", "", "a"]), ("", ["", "", ""])]:
            scores = corpus.ranks(q, ts)
            self.assertEqual(len(scores), 5)
            for order in scores:
                self.assertEqual(sorted(order), list(range(1, len(ts)+1)))
            base = corpus.text._rank(q, ts, [2012]*len(ts))
            for order, expected in zip(scores[:3], base[1:4], strict=True):
                self.assertEqual([expected.index(i)+1 for i in range(len(ts))], order)

    def test_tfidf_uses_raw_repetition_and_jaccard_counts_union(self):
        titles = ["red", "blue red", "red red blue", "blue red green", "green"]
        _, coverage, _, tfidf, jaccard = corpus.ranks("red red blue", titles)
        self.assertEqual(coverage, [4, 1, 2, 3, 5])
        self.assertEqual(jaccard, [4, 1, 2, 3, 5])
        self.assertEqual(tfidf[2], 1)
        self.assertEqual(tfidf[4], 5)
        self.assertLess(tfidf[1], tfidf[3])
        self.assertEqual(corpus.ranks("red", ["blue"]*4), [[1, 2, 3, 4]]*5)
        with self.assertRaises(ValueError):
            corpus.ranks("red", [])


class PanelTests(unittest.TestCase):
    def test_order_and_annotation_independent_ranks(self):
        rows, titles = dataset()
        a = panel(rows, titles)
        b = panel([record(42, reversed(range(200, 220)), high=[202], partial=[203])], titles)
        self.assertEqual(a["meta"], b["meta"])
        items = a["rows"][0]["items"]
        self.assertEqual([t[:5] for t in items], [t[:5] for t in b["rows"][0]["items"]])
        ids = sorted(range(200, 220), key=lambda pid: sha256(f"vf-rel|42|{pid}".encode()).hexdigest())
        self.assertEqual(items[ids.index(200)][-2:], [10000, 10000])
        self.assertEqual(items[ids.index(201)][-2:], [5000, 0])
        self.assertEqual([x[1] for x in items], list(range(1, 21)))
        self.assertNotIn("Study number", json.dumps(a))
        self.assertNotIn("An Enzyme Study", json.dumps(a))

    def test_intersection_rounding_and_response_order(self):
        rows, titles = dataset(22)
        rows += [record(42, range(200, 221), partial=[200]), record(42, [*range(200, 220), 221])]
        a = panel(rows, titles)
        self.assertEqual(a, panel(rows[::-1], titles))
        q, = a["rows"]
        self.assertEqual(q["annotators"], 3)
        self.assertEqual(len(q["items"]), 20)
        self.assertIn([5000, 3333], [x[-2:] for x in q["items"]])
        self.assertIn([1667, 0], [x[-2:] for x in q["items"]])
        self.assertEqual(a["meta"]["candidate_removals"]["outside_intersection"], 2)

    def test_filters_and_minimum_pool(self):
        rows, titles = dataset(22)
        titles["221"] = " ... "
        rows[0]["response"]["irrelevant"].extend([0, -1, "bad", "00219", "42"])
        rows += [record(43, range(200, 220)), record(44, range(200, 220)),
                 record(45, range(200, 220)), record(46, range(200, 219))]
        titles.update({"43": "enzyme 43", "44": "nonmatching", "46": "enzyme 46"})
        a = panel(rows, titles, {"43", "220"})
        m = a["meta"]
        self.assertEqual([m[k] for k in ("topics", "not_protein", "no_title", "earlier_seeds",
                                          "below_minimum")], [1]*5)
        self.assertEqual(m["candidate_removals"], dict(invalid=3, repeated=1, self_match=1,
                         earlier=1, no_title=1, outside_intersection=0, small_pool=19))
        with self.assertRaisesRegex(ValueError, "No eligible"):
            panel(rows[:1], titles, {"219", "220"})

    def test_invalid_and_ambiguous_response(self):
        rows, titles = dataset()
        rows[0]["response"]["partial"].append("0200")
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            panel(rows, titles)
        rows[0]["pmid"] = ""
        with self.assertRaisesRegex(ValueError, "seed"):
            panel(rows, titles)

    def test_transitive_title_and_pmid_links_across_roles(self):
        rows, titles = dataset()
        for seed, start in [(43, 300), (44, 400), (45, 500)]:
            ids = list(range(start, start+20))
            if seed == 43:
                ids[0] = 42
            rows.append(record(seed, ids))
            titles.update({str(i): f"Article {i}" for i in ids if i != 42})
            titles[str(seed)] = f"Protein {seed}"
        titles["301"] = "An Enzyme, Example!"
        titles["44"] = "an enzyme example"
        a = panel(rows, titles)
        self.assertEqual(a["meta"]["largest"], [3, 1])
        self.assertEqual(a, panel(rows[::-1], titles))
        titles["44"] = "Protein 44"
        self.assertEqual(panel(rows, titles)["meta"]["largest"], [2, 1, 1])

    def test_inventory_no_scoring_or_separate_categories(self):
        rows, titles = dataset()
        rows[0]["response"] = {"unlabelled": list(range(200, 220))}
        with patch.object(corpus, "ranks", side_effect=AssertionError), \
                patch.object(corpus, "_ratings", side_effect=AssertionError):
            m = corpus._panel(rows, titles, set(), score=False)
        self.assertEqual(m["candidates"], 20)
        self.assertNotIn("rows", m)

    def test_immutable_and_complete(self):
        rows, titles = dataset()
        with TemporaryDirectory() as tmp, patch.object(corpus.fetch_relish, "metadata", return_value=(rows, titles)), \
                patch.object(corpus.relish_exclusions, "excluded", return_value=set()):
            path = Path(tmp)
            transfer = path/"transfer.json"
            a = corpus.build(path)
            self.assertEqual(len(a["rows"][0]["items"]), 20)
            digest = corpus.text._save(transfer, a)
            self.assertEqual(digest, corpus.text._save(transfer, a))
            before = transfer.read_bytes()
            titles["207"] = "New article"
            with self.assertRaisesRegex(ValueError, "mismatch"):
                corpus.text._save(transfer, corpus.build(path))
            self.assertEqual(transfer.read_bytes(), before)
