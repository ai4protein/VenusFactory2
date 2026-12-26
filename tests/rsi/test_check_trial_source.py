"""Independent citation reconstruction tests using generated metadata only."""
from copy import deepcopy
import gzip
from io import StringIO
import json
from pathlib import Path
import random
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from scripts.evidence_lab import check_trial_source as check
from scripts.evidence_lab import trial_citations as builder


def source():
    rng = random.Random(190)
    keys = ["North", "south", "River", "wide", "sands", "coast", "port", "lake"]
    docs, refs = [], {}
    for i, n in enumerate([33, 29, 31, 54, 62, 43, 35, 30, 34, 36, 41, 45, 32, 37]):
        seed = str(i+1)
        title = " ".join(rng.choices(keys, k=4)) + " review " + seed
        docs.append(dict(id=seed, title=title))
        refs[seed] = [dict(id=str(1000*(i+1)+j), source="MED",
                           title=" ".join(rng.choices(keys, k=rng.randint(2, 10))) + f" {i} {j}")
                      for j in range(n)]
    refs["1"].extend([dict(id="00", source="MED", title="empty"),
                      dict(id="27", source="PMC", title="example"),
                      dict(id="19", source="MED", title="conflicting"),
                      dict(id="19", source="MED", title="other"),
                      dict(id="20", source="MED", title=""),
                      dict(id="21", source="MED", title=docs[-1]["title"]),
                      dict(id="14", source="MED", title="review outside"),
                      dict(id="22", source="MED", title="old title")])
    refs["3"].extend([refs["1"][0], refs["3"][0],
                      dict(id="25", source="MED", title="OLD-title!"),
                      dict(id="1001", source="MED", title="")])
    selected = list(refs)
    return docs, dict(selected=selected), refs, {"22", "1002"}


def synthetic_panel(docs, cohort, refs, omit):
    parts = builder._prepare(docs, cohort["selected"], refs, set(map(int, omit)))
    meta = parts[0]
    meta.update(cohort_sha256=builder._digest(cohort), source_sha256=builder._digest([docs, refs]))
    return dict(meta=meta, rows=builder._panel(*parts[1:]))


class CheckTrialSource(unittest.TestCase):
    def test_independent_regroup_and_full_numeric_replay(self):
        fixture = source()
        expected = synthetic_panel(*fixture)
        with (patch.object(builder, "_prepare", side_effect=AssertionError("producer")),
              patch.object(builder.relish_corpus, "ranks", side_effect=AssertionError("producer"))):
            parts = check.regroup(*fixture)
            self.assertEqual(parts[0], expected["meta"])
            result = check.compare(parts, expected)
        self.assertEqual(result["groups"], 2)
        self.assertEqual(result["reviews"], 12)
        self.assertEqual(result["scores"], 2*6*9*16)
        self.assertEqual(result["disagreements"], 0)

    def test_inconsistent_groups_metadata_and_numeric_edits(self):
        fixture = source()
        original = synthetic_panel(*fixture)
        parts = check.regroup(*fixture)
        for change in ("topic", "pools", "methods", "metadata", "float", "value", "bool"):
            altered = deepcopy(original)
            row = altered["rows"][0]
            entries = row["reviews"][0]
            if change == "topic":
                row["topic"] = True
            elif change == "pools":
                entries.pop()
            elif change == "methods":
                entries[0].pop()
            elif change == "metadata":
                altered["meta"]["assignment_sha256"] = "reassigned"
            elif change == "float":
                entries[0][0] = float(entries[0][0])
            elif change == "value":
                entries[0][0] += 1000
            else:
                entries[0][0] = False
            with self.subTest(change=change), self.assertRaises(ValueError):
                check.compare(parts, altered)

    def test_query_filter_and_hash_selection(self):
        docs = [dict(id=str(k), source="MED", title=f"Protein index {k}",
                     isOpenAccess="Y", firstPublicationDate="2025-10-10", hasReferences="Y")
                for k in range(1, 15)]
        docs[0]["title"] = "PROTEIN-index_2"
        docs[2]["id"] = "003"
        docs[3]["firstPublicationDate"] = "2024-12-31"
        docs[4]["isOpenAccess"] = "N"
        docs[5]["hasReferences"] = "N"
        docs[6]["title"] = "Index 7"
        docs[7]["source"] = "PMC"
        with patch.object(builder.fetch, "LIMIT", 5):
            cohort = builder.fetch.select([dict(hits=len(docs), items=docs)], {9})
        self.assertEqual(check.selection(docs[::-1], {"9"}, limit=5), cohort)
        self.assertEqual((cohort["eligible"], cohort["unique"]), (7, 6))
        with self.assertRaises(ValueError):
            check.selection(docs + docs[:1], set(), limit=1)

    def test_prior_identifier_coverage_and_qrels(self):
        rows = [dict(pmid="0007", response={"a": [8, "09"], "b": ["2"]})]
        inputs = [gzip.compress(json.dumps(rows).encode()), b"121 0 081 ?\n115 0 6 ?",
                  b"3 0 6 ?\n05 0 010 ?"]
        with (patch.object(check, "_history", return_value={"1", "2"}),
              patch.object(check, "_checked", side_effect=inputs)):
            self.assertEqual(check.exclusions(Path("external")), {"1", "2", "6", "7", "8", "9", "10", "81"})
        with patch.object(Path, "read_bytes", return_value=b"modified"), self.assertRaises(ValueError):
            check._checked(Path("dummy"), "wrong")

    def test_raw_historical_inventory(self):
        sources = []

        def stream(path, *args, **kwargs):
            sources.append(path.name)
            if path.name == "bioasq.jsonl":
                return StringIO('{"gold":[{"pmid":"https://pubmed.ncbi.nlm.nih.gov/0001/"},{"pmid":""}]}')
            if path.name == "records.csv":
                return StringIO("id\nMED/03\n")
            if path.name == "records.jsonl":
                return StringIO('{"pmid":4}')
            raise AssertionError("Unexpected archive")

        with (patch.object(check, "_checked", return_value=b"05\n6\n"),
              patch.object(check, "HISTORY", check.audit.digest("1\n2\n3\n4\n5\n6\n7\n")),
              patch.object(check.gzip, "open", return_value=StringIO('{"candidates":[{"pmid":"2"}]}')),
              patch.object(Path, "read_bytes", return_value=b"100 0 7 ?\n") as clef,
              patch.object(check, "open", new=stream, create=True),
              patch.object(Path, "open", new=stream)):
            self.assertEqual(check._history(Path("history")), set("1234567"))
            self.assertEqual(clef.call_count, 6)
            self.assertEqual(sources.count("records.csv"), 7)
            self.assertEqual(sources.count("records.jsonl"), 3)

    def test_cache_urls_cursors_and_incomplete_page(self):
        def page(params, items, cursor, endpoint="search"):
            url = check.SERVICE + endpoint + "?" + urlencode(dict(**params, format="json", pageSize=1000))
            return dict(url=check.audit.digest(url), hits=2, items=items, cursor=cursor)

        first = page(dict(query=check.QUERY, cursorMark="*", resultType="lite"), ["a"], "a+b")
        last = page(dict(query=check.QUERY, cursorMark="a+b", resultType="lite"), ["b"], None)
        refs = page(dict(page=1), ["c", "d"], None, "MED/1/references")
        with patch.object(check.audit, "read", side_effect=[first, last, refs]):
            self.assertEqual(check.records(Path(".")), ["a", "b"])
            self.assertEqual(check.records(Path("."), "1"), ["c", "d"])
        for bad in (dict(last, cursor=None, items=[]), dict(last, hits=3), dict(last, url="other")):
            with patch.object(check.audit, "read", side_effect=[first, bad]), self.assertRaises(ValueError):
                check.records(Path("."))

    def test_sealed_inventory_precedes_scoring(self):
        fixture = source()
        docs, cohort, refs, omit = fixture
        saved = synthetic_panel(*fixture)
        with (patch.object(check, "exclusions", return_value=omit),
              patch.object(check, "records", side_effect=lambda f, s=None: docs if s is None else refs[s]),
              patch.object(check, "selection", return_value=cohort),
              patch.object(check, "CACHE", saved["meta"]["source_sha256"]),
              patch.object(check.audit, "read", side_effect=[saved, saved["meta"], cohort])):
            self.assertEqual(check.verify(Path("."))["disagreements"], 0)
        with (patch.object(check.audit, "read", side_effect=[saved, {}]),
              patch.object(check, "evaluate", side_effect=AssertionError("sealed")),
              self.assertRaisesRegex(ValueError, "sealed inventory")):
            check.verify(Path("."))


if __name__ == "__main__":
    unittest.main()
