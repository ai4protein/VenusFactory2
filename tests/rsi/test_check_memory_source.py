"""Synthetic checks only. No raw RELISH files or external requests are needed."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import check_memory_source as audit


def response(seed, yes, partial=(), no=()):
    return dict(pmid=seed, response=dict(relevant=list(yes), partial=list(partial), irrelevant=list(no)))


def example():
    labels = [response("1", [2, 3], [4], [1, *range(5, 29)]),
              response("1", [2, 2], [3], [1, *range(4, 28)]),
              response("30", [31], (), [32, 33]), response("40", [41]), response("50", [51]),
              response("60", [61])]
    raw = {str(i): "title "+str(i) for i in range(1, 61)}
    raw.update({"1": "a protein", "30": "a kinase", "40": "an enzyme", "50": "a book"})
    raw.pop("60")
    raw.pop("27")
    return labels, raw, {"26", "40"}


class MemoryRanks(TestCase):
    def test_tie_order_and_empty_terms(self):
        self.assertEqual(audit.positions("", ["a", "", "b"]), [[i]*5 for i in range(1, 4)])
        self.assertEqual(audit.positions("abc", ["xyz", "abc", "abc"]), [[3]*5, [1]*5, [2]*5])
        with self.assertRaises(ValueError):
            audit.positions("abc", [])

    def test_five_scores(self):
        # Only the full shared term counts towards overlap. Partial character
        # agreement changes cosine; repeated terms affect BM25 and TF-IDF.
        docs = ["abc abc", "abcd ef", "abc def", "abc"]
        ranks = audit.positions("abc def", docs)
        for column in zip(*ranks):
            self.assertEqual(sorted(column), [1, 2, 3, 4])
        self.assertEqual(ranks[2], [1]*5)
        self.assertLess(ranks[0][0], ranks[3][0])
        self.assertEqual(ranks[1][1], 4)
        self.assertEqual(ranks[1][4], 4)
        partial, unrelated = audit.positions("abcd", ["abce", "none"])
        self.assertEqual((partial[2], unrelated[2]), (1, 2))

    def test_development_labels_in_neutral_order(self):
        query = dict(topic="T", family="F", refs=[("1", "a", "shared"), ("2", "b", "shared")],
                     text="protein")
        candidates = [dict(title="xyz", doi="", pmid="", rank=i) for i in range(1, 201)]
        candidates[0].update(doi="b")
        candidates[1].update(pmid="2")
        candidates[2].update(title="shared")
        candidates[4].update(pmid="1", doi="b")
        candidates[10].update(pmid="1")
        result = audit.bio_row(query, candidates)
        self.assertEqual(result["provider_hits"], 1)
        self.assertEqual(sorted(r[-1] for r in result["items"]), [0]*197+[1, 2, 2])
        self.assertEqual(result, audit.bio_row(query, candidates[::-1]))
        with self.assertRaises(ValueError):
            audit.bio_row(query, candidates[1:] + [candidates[1]])


class ExpertInput(TestCase):
    def test_connected_components_overlap_across_roles(self):
        titles = {"1": "a", "2": "b", "3": "c", "4": "c", "10": "d", "11": "e", "12": "q"}
        by_seed = {"2": ["1"], "1": ["3"], "10": ["4"], "11": ["12"]}
        groups = audit.aliases(titles, by_seed)
        self.assertEqual(groups["1"], audit.digest("vf-group|1"))
        self.assertEqual(groups["1"], groups["2"])
        self.assertEqual(groups["2"], groups["10"])
        self.assertNotEqual(groups["11"], groups["10"])

    def test_intersection_quality_and_missing_fields(self):
        args = example()
        panel = audit.expert_panel(*args)
        self.assertEqual(len(panel["rows"]), 1)
        self.assertEqual(panel["meta"]["candidate_removals"],
                         dict(invalid=0, repeated=1, earlier=1, no_title=1, self_match=1,
                              outside_intersection=1, small_pool=3))
        self.assertEqual(panel["meta"]["earlier_seeds"], 1)
        self.assertEqual(panel["meta"]["not_protein"], 1)
        self.assertEqual(panel["meta"]["no_title"], 1)
        self.assertEqual(panel["meta"]["below_minimum"], 1)
        row, = panel["rows"]
        self.assertEqual(row["annotators"], 2)
        self.assertEqual(len(row["items"]), 24)
        self.assertEqual(sorted(r[5:] for r in row["items"]),
                         [[0, 0]]*21 + [[2500, 0], [7500, 5000], [10000, 10000]])
        self.assertEqual(panel, audit.expert_panel(args[0][::-1], *args[1:]))

    def test_realized_scores_cannot_change_rankings(self):
        rows, titles, skipped = example()
        base = audit.expert_panel(rows, titles, skipped)
        for record in rows:
            bands = record["response"]
            bands["irrelevant"], bands["relevant"] = bands["relevant"], bands["irrelevant"]
        other = audit.expert_panel(rows, titles, skipped)
        self.assertEqual(base["meta"], other["meta"])
        self.assertEqual([a[:5] for a in base["rows"][0]["items"]],
                         [b[:5] for b in other["rows"][0]["items"]])
        with self.assertRaisesRegex(ValueError, "Differences"):
            audit.compare(base, other)

    def test_vote_consistency_and_nearest_even(self):
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            audit._votes(dict(relevant=["01"], partial=[1], irrelevant=[]))
        self.assertEqual(audit._aggregate([1]+[0]*15), [312, 0])
        self.assertEqual(audit._aggregate([1]*3+[0]*13), [938, 0])
        self.assertEqual(audit._aggregate([2]+[0]*31), [312, 312])
        with self.assertRaises(ValueError):
            audit._aggregate([])

    def test_checks_all_cells_and_metadata(self):
        original = audit.expert_panel(*example())
        self.assertEqual(audit.compare(original, original),
                         dict(questions=1, families=1, candidates=24, ranks=120, labels=48, disagreements=0))
        for column in range(7):
            mutated = deepcopy(original)
            mutated["rows"][0]["items"][0][column] += 1
            with self.subTest(column=column), self.assertRaises(ValueError):
                audit.compare(original, mutated)
        altered = deepcopy(original)
        altered["rows"][0]["annotators"] = 2.0
        with self.assertRaises(ValueError):
            audit.compare(original, altered)

    def test_offline_cache_checks_requested_members(self):
        fake = dict(requested=["101", "102"], titles={"102": "Text_here!"})
        with patch.object(audit, "read", return_value=fake) as lookup:
            self.assertEqual(audit._pages(Path("cache"), ["102", "101"]), {"102": "text here"})
            lookup.assert_called_once_with(Path("cache/metadata")/(audit.digest("101,102")+".json"))
            with self.assertRaisesRegex(ValueError, "Incorrect title"):
                audit._pages(Path("cache"), ["101"])
            fake["titles"]["103"] = "extra"
            with self.assertRaisesRegex(ValueError, "Incorrect title"):
                audit._pages(Path("cache"), ["101", "102"])

    def test_rebuild_exclusions(self):
        entries = [audit.digest("10")]
        with patch.object(audit, "EXCLUSIONS", audit.digest(entries[0]+"\n")):
            self.assertEqual(audit._exclusion_set({"10", "11"}, dict(excluded=entries)), {"10"})
            with self.assertRaises(ValueError):
                audit._exclusion_set({"11"}, dict(excluded=entries))
            with self.assertRaises(ValueError):
                audit._exclusion_set({"11"}, dict(excluded=[]))
