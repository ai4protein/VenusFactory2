"""Cross-year replay on in-memory bibliographies only."""
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from scripts.evidence_lab import check_replication_source as audit
from scripts.evidence_lab import fetch_replication_titles as producer


def item(pid, name, source="MED"):
    return dict(id=str(pid), title=name, source=source)


def query(pid, name):
    return dict(item(pid, name), isOpenAccess="Y", hasReferences="Y", firstPublicationDate="2024-09-01")


def example():
    old = [item(701, "Protein survey 701"), item(702, "Older results")]
    past = {"701": [item("00711", "Protein survey 711"), item(712, "Other title", "PMC"),
                    item(" 713 ", ""), item("", "Untyped")]}
    earlier, forbidden = producer._blocked({99}, old, past)
    docs = [query(i, f"Protein survey {i}") for i in range(1, 10)]
    docs.extend([query(701, "Protein new"), query(711, "Protein other"),
                 query(901, "Protein_survey 701!"), query(902, "PROTEIN SURVEY 711!"),
                 query(903, "Protein survey 2"), query(99, "Protein legacy")])
    with patch.object(producer, "LIMIT", 6):
        plan = producer.select([dict(items=docs, hits=len(docs))], earlier, forbidden)
    refs = {s: [item(10000*int(s)+j, f"Survey {s} article {j}") for j in range(34)]
            for s in plan["selected"]}
    a, b = plan["selected"][:2]
    refs[a].extend([item(702, "One"), item(711, "Two"), item(713, "Three"), item(99, "Four"),
                    item(801, "Older results"), item(801, "Duplicate"), item(802, "Other_Title"),
                    item(803, "Untyped"), item(804, "Protein survey 711"), item(805, "Final")])
    refs[b].extend([item(801, "Conflict"), item(802, ""), item(806, "final")])
    prepared = producer._prepare(docs, plan["selected"], refs, earlier, forbidden)
    meta = prepared[0]
    meta.update(cohort_sha256=producer.original._digest(plan),
                source_sha256=producer.original._digest([docs, refs]))
    panel = dict(meta=meta, rows=producer.original._panel(*prepared[1:]))
    return old, past, docs, plan, refs, panel


class CheckReplicationSource(unittest.TestCase):
    def test_complete_cross_year_source_and_rank_reproduction(self):
        old, past, docs, plan, refs, panel = example()
        earlier = audit.inventory(old, past)
        history = {"99"}
        omit, names = audit.exclusions(history, earlier)
        self.assertEqual(omit, {"99", "701", "702", "711", "713"})
        self.assertIn("other title", names)
        self.assertIn("untyped", names)
        self.assertEqual(audit.select(docs[::-1], omit, names, limit=6), plan)
        with (patch.object(producer.original, "_prepare", side_effect=AssertionError("builder")),
              patch.object(producer.original.relish_corpus, "ranks", side_effect=AssertionError("builder"))):
            parts, counts = audit.regroup(docs, plan, refs, history, earlier, producer.OLD_COHORT)
            self.assertEqual(panel["meta"], parts[0])
            self.assertEqual(audit.trial.compare(parts, panel)["scores"], 6*9*16)
        self.assertEqual(parts[0]["removed"]["prior_title"], 5)
        self.assertEqual(parts[0]["removed"]["prior"], 4)
        self.assertEqual(parts[0]["prior_title_ids"], 4)
        self.assertEqual(parts[0]["removed"]["alias"], 2)
        self.assertEqual(len(counts["before"]), 4)
        self.assertTrue(all(pair["pmids"] and pair["titles"] for pair in counts["before"].values()))
        self.assertTrue(all(pair == {"pmids": 0, "titles": 0} for pair in counts["after"].values()))

    def test_residual_pmids_and_titles_fail_even_if_counts_are_unchanged(self):
        old, past, docs, plan, refs, _ = example()
        earlier = audit.inventory(old, past)
        args = (docs, plan, refs, {"99"}, earlier, producer.OLD_COHORT)
        omit, forbidden = audit.exclusions({"99"}, earlier)
        extra, _ = audit._aliases(refs, omit, forbidden)
        for field, key, value in ((2, "711", "new"), (3, "701", "new"),
                                  (3, "2234", "other title"), (3, "99", "prior")):
            parts = audit.trial.regroup(docs, plan, refs, omit | extra)
            parts[field].pop(next(iter(parts[field])))
            parts[field][key] = value
            with (self.subTest(field=field, key=key), patch.object(audit.trial, "regroup", return_value=parts),
                  self.assertRaisesRegex(ValueError, "Retained")):
                audit.regroup(*args)

    def test_cross_year_query_leak_before_grouping(self):
        old, past, docs, plan, refs, _ = example()
        plan["selected"][0] = "901"
        with self.assertRaisesRegex(ValueError, "Prior review"):
            audit.regroup(docs, plan, refs, set(), audit.inventory(old, past), producer.OLD_COHORT)

    def test_search_identity_pagination_and_year(self):
        def page(cursor, next_cursor, year=2024):
            query_text = producer.QUERY.replace("2024", str(year))
            url = producer.fetch.BASE + "search?" + urlencode(dict(
                query=query_text, cursorMark=cursor, resultType="lite", format="json", pageSize=1000))
            return dict(hits=2, items=[cursor], cursor=next_cursor, url=producer.fetch.sha(url))

        first = page("*", "c/d+")
        second = page("c/d+", None)
        with patch.object(audit, "read", side_effect=[first, second]):
            self.assertEqual(audit.reviews(Path("test")), ["*", "c/d+"])
        for pages in ([page("*", "*")], [page("*", "c/d+", 2025)],
                      [first, dict(second, hits=3)], [first, dict(second, items=[])]):
            with patch.object(audit, "read", side_effect=pages), self.assertRaises(ValueError):
                audit.reviews(Path("test"))

    def test_prior_cache_reconstructed_from_every_record(self):
        old, past, *_ = example()
        plan = {"selected": list(past)}
        with (patch.object(audit.trial, "exclusions", return_value={"99"}),
              patch.object(audit.trial, "records", side_effect=lambda f, s=None: old if s is None else past[s]),
              patch.object(audit.trial, "selection", return_value=plan),
              patch.object(audit, "read", return_value=plan),
              patch.object(audit.trial, "CACHE", audit.trial.fingerprint([old, past]))):
            folder = Path("scratch/replication-validation")
            previous = audit.previous(folder)
            self.assertEqual(previous[1], audit.inventory(old, past))
            old[-1]["title"] = "Changed even though not selected"
            with self.assertRaisesRegex(ValueError, "Changed 2025"):
                audit.previous(folder)
            with self.assertRaisesRegex(ValueError, "Separate year"):
                audit.previous(folder.parent/"trial-validation")

    def test_released_panel_replay_and_tampering(self):
        old, past, docs, plan, refs, panel = example()
        frozen = deepcopy(panel["meta"])
        cache = {"panel.json": panel, "inventory.json": frozen, "cohort.json": plan}
        previous = ({"99"}, audit.inventory(old, past), producer.OLD_COHORT)
        selector = audit.select
        with (patch.object(audit, "read", side_effect=lambda p: cache[p.name]),
              patch.object(audit, "previous", return_value=previous),
              patch.object(audit, "reviews", return_value=docs),
              patch.object(audit, "select", side_effect=lambda *args: selector(*args, limit=6)),
              patch.object(audit.trial, "records", side_effect=lambda _, s: refs[s])):
            root = Path("local")
            self.assertEqual(audit.verify(root)["disagreements"], 0)
            row = panel["rows"][0]["reviews"][0][0]
            row[0] += 1000
            with self.assertRaisesRegex(ValueError, "score cells"):
                audit.verify(root)
            row[0] -= 1000
            refs[plan["selected"][0]][0]["title"] = "Other text"
            with (patch.object(audit.trial, "compare", side_effect=AssertionError("scores opened")),
                  self.assertRaisesRegex(ValueError, "Reconstructed inventory")):
                audit.verify(root)
            frozen["topics"] = 99
            with self.assertRaisesRegex(ValueError, "sealed inventory"):
                audit.verify(root)


if __name__ == "__main__":
    unittest.main()
