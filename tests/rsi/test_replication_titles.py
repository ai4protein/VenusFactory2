"""Synthetic 2024 and 2025 metadata. Neither network access nor real scoring."""
from hashlib import sha256
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from scripts.evidence_lab import fetch_replication_titles as replication


def article(pid, title, source="MED"):
    return dict(id=str(pid), source=source, title=title)


def review(pid, title=None):
    return dict(article(pid, title or f"Protein survey {pid}"), firstPublicationDate="2024-01-01",
                isOpenAccess="Y", hasReferences="Y")


def fixture():
    seeds = [str(i) for i in range(1, 7)]
    docs = [review(s) for s in seeds]
    cites = {s: [article(1000*int(s)+j, f"Report {s} sample {j}") for j in range(30)] for s in seeds}
    return docs, seeds, cites


class ReplicationTitles(unittest.TestCase):
    def test_entire_earlier_search_and_unfiltered_references(self):
        previous = {51}
        docs = [review(2), review(3, "Not selected")]
        sources = {"2": [article("0007", "Name #One"), article(8, ""),
                         article("9", "Other Source", "PMC"), article("", "No match")]}
        ids, names = replication._blocked(previous, docs, sources)
        self.assertEqual(ids, {2, 3, 7, 8, 51})
        self.assertEqual(previous, {51})
        self.assertEqual(names, {"protein survey 2", "not selected", "name one",
                                 "other source", "no match"})

    def test_year_cohort_selection_seed_order_and_overlap(self):
        docs = [review(i) for i in range(1, 17)]
        docs[0]["firstPublicationDate"] = "2025-01-01"
        docs[1]["hasReferences"] = "N"
        docs[2]["isOpenAccess"] = "N"
        docs[3]["source"] = "OTHER"
        docs[4]["title"] = "Index"
        docs[5]["id"] = "006"
        docs[8]["title"] = "Protein: Survey-10"
        earlier = {7}
        blocked = {"protein survey 8"}
        with patch.object(replication, "LIMIT", 6):
            plan = replication.select([dict(items=docs[::-1], hits=16)], earlier, blocked)
            self.assertEqual(plan["eligible"], 8)
            self.assertEqual(plan["unique"], 7)
            self.assertIn("2024-01-01 TO 2024-12-31", plan["query"])
            self.assertNotIn("2025", plan["query"])
            ordered = sorted(range(9, 17), key=lambda n: sha256(f"vf-replication-seed|{n}".encode()).digest())
            duplicate = max((9, 10), key=ordered.index)
            self.assertEqual(plan["selected"], [str(n) for n in ordered if n != duplicate][:6])
            self.assertEqual(plan, replication.select([dict(items=docs, hits=16)], earlier, blocked))
            with self.assertRaises(ValueError):
                replication.select([dict(items=docs, hits=15)], earlier, blocked)
            with self.assertRaises(ValueError):
                replication.select([dict(items=docs, hits=16)], set(range(1, 17)), blocked)

    def test_alias_preserves_other_conflicts_and_counts(self):
        docs, selected, citations = fixture()
        citations["1"].extend([article(70, "Earlier Title!"), article(70, "Alternate"),
                                article(71, "Earlier title"), article(72, "Alias"),
                                article("001", "earlier title")])
        citations["2"].extend([article(70, "Alternate"), article(73, "alias"),
                                article(74, "EARLIER_TITLE")])
        blocked = {71, 72}
        result = replication._prepare(docs, selected, citations, blocked, {"earlier title"})
        meta, groups, _, titles, owner = result
        self.assertEqual(len(groups), 1)
        self.assertEqual(meta["historical_ids"], 2)
        self.assertEqual(meta["prior_title_ids"], 2)
        self.assertEqual(meta["removed"]["prior"], 2)
        self.assertEqual(meta["removed"]["prior_title"], 3)
        self.assertEqual(meta["removed"]["repeated"], 1)
        self.assertEqual(meta["removed"]["alias"], 1)
        self.assertEqual(meta["removed"]["noncanonical"], 1)
        self.assertEqual(sum(meta["removed"].values()) + meta["candidates"], meta["references"])
        self.assertEqual(len(owner), 180)
        self.assertFalse(any(int(pid) < 1000 for pid in titles))

    def test_pinned_prior_inventory_is_required(self):
        root = Path("work/replication-validation")
        docs, selected, citations = fixture()
        cohort = dict(selected=selected)
        fingerprint = replication.original._digest
        meta = dict(source_sha256=fingerprint([docs, citations]), cohort_sha256=fingerprint(cohort))
        with (patch.object(replication, "OLD_SOURCE", meta["source_sha256"]),
              patch.object(replication, "OLD_COHORT", meta["cohort_sha256"]),
              patch.object(replication.original, "build", return_value=meta) as build,
              patch.object(replication.fetch, "read", return_value=cohort),
              patch.object(replication.fetch, "prior", return_value={50}),
              patch.object(replication.fetch, "Bibliography") as previous):
            previous.return_value.reviews.return_value = [dict(items=docs)]
            previous.return_value.references.side_effect = citations.__getitem__
            found, _ = replication.previous(root)
            self.assertEqual(len(found), 187)
            build.assert_called_once_with(root.parent/"trial-validation", score=False)
            previous.assert_called_once_with(root.parent/"trial-validation", online=False)
            citations["1"].pop()
            with self.assertRaisesRegex(ValueError, "bibliographies"):
                replication.previous(root)
            with self.assertRaisesRegex(ValueError, "distinct directory"):
                replication.previous(root.parent/"trial-validation")

    def test_cache_identity_uses_new_year_for_search_only(self):
        root = Path("synthetic")
        search = dict(query=replication.QUERY, cursorMark="*", resultType="lite")
        records = {}
        for name, endpoint, params in (("search-0.json", "search", search),
                                       ("9-1.json", "MED/9/references", dict(page=1))):
            url = replication.fetch.BASE + endpoint + "?" + urlencode(dict(**params, format="json", pageSize=1000))
            records[name] = dict(url=sha256(url.encode()).hexdigest(), hits=0, items=[], cursor=None)
        with (patch.object(replication.fetch, "read", side_effect=lambda p: records[p.name]),
              patch.object(replication.fetch, "urlopen", side_effect=AssertionError("offline"))):
            cache = replication.Bibliography(root)
            self.assertEqual(cache.reviews(), [records["search-0.json"]])
            self.assertEqual(cache.references("9"), [])
            self.assertIn("2025-01-01", replication.fetch.QUERY)
            with self.assertRaises(ValueError):
                replication.fetch.Bibliography(root).reviews()
            with self.assertRaises(ValueError):
                cache.collect()

    def test_closed_coverage_and_synthetic_panel(self):
        root = Path("synthetic")
        docs, seeds, citations = fixture()
        with (patch.object(replication, "previous", return_value=(set(), set())),
              patch.object(replication, "Bibliography") as factory):
            cache = factory.return_value
            cache.cohort.return_value = (dict(selected=seeds), docs)
            cache.references.side_effect = citations.__getitem__
            with patch.object(replication.original, "_panel", side_effect=AssertionError("closed")):
                meta = replication.build(root)
                self.assertNotIn("rows", meta)
                factory.assert_called_once_with(root, online=False)
                with self.assertRaises(TypeError):
                    replication.build(root, score="false")
            expanded = replication.build(root, score=True)
            self.assertEqual(expanded["meta"], meta)
            self.assertEqual(len(expanded["rows"]), 1)
            reviews = expanded["rows"][0]["reviews"]
            self.assertEqual(len(reviews), 6)
            self.assertTrue(all(len(r) == 9 and all(len(p) == 16 for p in r) for r in reviews))


if __name__ == "__main__":
    unittest.main()
