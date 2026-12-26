"""Synthetic-only checks for closed review inventories and the optional scoring gate."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlencode

from scripts.evidence_lab import direct_panels as d


def _review(pid, year="2023", **fields):
    row = dict(id=str(pid), title=f"Protein fixture {pid}", source="MED",
               firstPublicationDate=year+"-01-01", isOpenAccess="Y", hasReferences="Y")
    return dict(row, **fields)


def _pack(value):
    return json.dumps(value, sort_keys=True).encode()


def _hash(raw):
    return sha256(raw).hexdigest()


class SamplingTests(TestCase):
    @patch.object(d, "SAMPLE", 2)
    def test_selection_is_salted_deduplicated_and_order_invariant(self):
        for year, salt in (("2023", "vf-direct-review|"), ("2022", "vf-direct-replication|")):
            docs = [_review(1, year), _review(2, year, title="PROTEIN Fixture-1!"),
                    _review(3, year, title="Proteins: fixture 3"), _review(4, year),
                    _review(5, year), _review(6, year, source="OTHER"), _review("07", year),
                    _review(8, year, isOpenAccess="N"), _review(9, year, title="Proteinlike"),
                    _review(10, year, hasReferences="N"), _review(11, "1990")]
            prior = {4}, {"protein fixture 5"}
            result = d._select(year, docs, *prior)
            self.assertEqual(result, d._select(year, docs[::-1], *prior))
            def key(p):
                return _hash((salt+p).encode())

            representative = min(("1", "2"), key=key)
            self.assertEqual(result["selected"], sorted((representative, "3"), key=key))
            self.assertEqual((result["eligible"], result["unique"]), (3, 2))
            with self.assertRaisesRegex(ValueError, "Insufficient"):
                d._select(year, docs, {3, 4}, prior[1])
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                d._select(year, docs + docs[:1], *prior)

    def test_exclusions_use_all_earlier_search_and_reference_records(self):
        docs = [_review(11), _review(12, isOpenAccess="N")]
        refs = {"11": [dict(id="13", source="MED", title=""),
                       dict(id="14", source="OTHER", title="An-ALIAS!")]}
        hashes = dict.fromkeys(("fetch_direct.py", "rules.json", "cohort.json",
                                "inventory.json", "retrieval.jsonl"), "abc")
        old = {10}, {"old"}, {"ids": 1}
        (blocked, names, info), earlier = d._extend(old, (docs, refs, hashes, {}))
        self.assertEqual(blocked, {10, 11, 12, 13})
        self.assertEqual(names, {"old", "protein fixture 11", "protein fixture 12", "an alias"})
        self.assertEqual(earlier, (blocked - {10}, names - {"old"}))
        self.assertEqual((info["direct_search"], info["direct_references"]), (2, 2))
        self.assertEqual(old[:2], ({10}, {"old"}))

    def test_hash_pinning_accepts_newlines_only(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture"
            path.write_bytes(b"x\r\ny\r\n")
            self.assertEqual(d._read(path, _hash(b"x\ny\n")), b"x\ny\n")
            with self.assertRaisesRegex(ValueError, "Changed"):
                d._read(path, _hash(b"x\nz\n"))
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                d._json(b'{"outer":{"a":1,"a":1}}')


class InventoryTests(TestCase):
    """Construct two temporary cohorts and their receipts without opening a data cache."""

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.history = {1}, {"past"}, {"ids": 1, "titles": 1}
        self.bundles = {}
        for p in (patch.object(d, "SAMPLE", 6), patch.object(d, "ARCHIVE", self.folder/"public"),
                  patch.object(d, "YEARS", d.YEARS.copy()),
                  patch.object(d, "_history", return_value=self.history)):
            p.start()
            self.addCleanup(p.stop)
        first = self.year("2023", 20, self.history)
        self.year("2022", 50, d._extend(self.history, first)[0])
        ranker = patch.object(d.trial, "_panel", return_value=[{"topic": 1}])
        self.ranker = ranker.start()
        self.addCleanup(ranker.stop)

    def year(self, year, start, previous):
        directory, salt, script, _ = d.YEARS[year]
        public, cache = d.ARCHIVE / year, self.folder / directory
        public.mkdir(parents=True)
        (cache / "refs").mkdir(parents=True)
        docs = [_review(start+i, year) for i in range(6)]
        docs.append(_review(start+6, year, isOpenAccess="N"))
        cohort = d._select(year, docs, *previous[:2])
        selected = cohort["selected"]
        refs = {s: [dict(source="MED", id=s+str(i), title=f"Fixture {s} {i}")
                    for i in range(10, 40)] for s in selected}
        requests = [dict(at=3, error="temporary")]

        def page(path, endpoint, params, records, hits, cursor=""):
            query = urlencode([*params, ("format", "json"), ("pageSize", 1000)])
            url = _hash((d.api.BASE + endpoint + "?" + query).encode())
            body = _hash(_pack(records))
            path.write_bytes(_pack(dict(url=url, body=body, items=records, hits=hits, cursor=cursor)))
            requests.append(dict(at=4, request=url, body=body, returned=len(records)))

        for n, part in enumerate((docs[:3], docs[3:])):
            page(cache / f"search-{n}.json", "search",
                 [("query", cohort["query"]), ("cursorMark", ("*", "next")[n]),
                  ("resultType", "lite")], part, len(docs), "next")
        for s in selected:
            page(cache / "refs" / f"{s}-1.json", "MED/"+s+"/references",
                 [("page", 1)], refs[s], len(refs[s]))
        rules = dict(history=previous[2], query=cohort["query"], order_prefix=salt,
                     limit=6, score=False, api=d.api.BASE, page_size=1000,
                     source_fields=list(docs[0]), reference_fields=["source", "id", "title"],
                     scripts_sha256={script: _hash(b"raise AssertionError")})
        rule_hash = _hash(_pack(rules))
        meta = d.replica._prepare(docs, selected, refs, *previous[:2])[0]
        for name in ("prior_source_sha256", "prior_cohort_sha256"):
            meta["legacy_2025_"+name] = meta.pop(name)
        meta.update(source_sha256=d._digest([docs, refs]), cohort_sha256=d._digest(cohort),
                    rules_sha256=rule_hash, history=previous[2])
        events = [dict(action="locked", at=1, rules_sha256=rule_hash),
                  dict(action="start", at=2, online=True, rules_sha256=rule_hash),
                  dict(action="inventory", at=5, inventory_sha256=d._digest(meta))]
        files = {script: b"raise AssertionError", "rules.json": _pack(rules),
                 "rules.sha256": rule_hash.encode(), "events.jsonl": b"\n".join(map(_pack, events)),
                 "retrieval.jsonl": b"\n".join(map(_pack, requests)),
                 "cohort.json": _pack(cohort), "inventory.json": _pack(meta)}
        if year == "2022":
            files["overlap.json"] = _pack({f"overlap_{source}_{what}": 0
                                          for source in ("history", "full2023", "used2023")
                                          for what in ("id", "title")})
        for name, data in files.items():
            parent = cache if name in ("cohort.json", "inventory.json", "overlap.json") else public
            (parent / name).write_bytes(data)
        hashes = {key: _hash(value) for key, value in files.items()}
        (public / "checksums.json").write_bytes(_pack(hashes))
        d.YEARS[year] = directory, salt, script, _hash(_pack(hashes))
        self.bundles[year] = cache, public, rules, requests, meta
        return docs, refs, hashes, files

    def test_default_closed_and_explicit_boolean(self):
        expected = {year: bundle[-1] for year, bundle in self.bundles.items()}
        self.assertEqual(d.build(self.folder), expected)
        for bad in (1, None, "False"):
            with self.assertRaises(TypeError):
                d.build(self.folder, bad)
        self.ranker.assert_not_called()
        opened = d.build(self.folder, score=True)
        self.assertEqual(opened, {y: dict(meta=m, rows=[{"topic": 1}]) for y, m in expected.items()})
        self.assertEqual(self.ranker.call_count, 2)
        for call in self.ranker.call_args_list:
            groups, queries, titles, owners = call.args
            self.assertEqual((len(groups), len(queries), len(titles), len(owners)), (1, 6, 180, 180))

    def test_second_inventory_must_pass_before_first_is_scored(self):
        cache = self.bundles["2022"][0]
        page = next((cache / "refs").glob("*.json"))
        source = d._json(page.read_bytes())
        for change in ({"body": "bad"}, {"url": "bad"}, {"hits": 29},
                       {"items": [dict(source["items"][0], extra="x")] + source["items"][1:]},
                       {"items": [dict(source["items"][0], title="changed")] + source["items"][1:]}):
            page.write_bytes(_pack(dict(source, **change)))
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError):
                d.build(self.folder, True)
        self.ranker.assert_not_called()

    def test_extra_pages_or_missing_duplicate_and_unused_receipts(self):
        cache, _, rules, requests, _ = self.bundles["2023"]
        for entries in (requests[2:], requests + requests[1:2]):
            with self.assertRaisesRegex(ValueError, "receipt"):
                d._Pages(cache, rules, entries).collect()
        reader = d._Pages(cache, rules, requests)
        reader.collect()
        with self.assertRaisesRegex(ValueError, "Unused"):
            reader.finish()
        (cache / "refs" / "unexpected.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Unused"):
            d.build(self.folder, True)
        self.ranker.assert_not_called()

    def test_log_and_history_integrity(self):
        cache, public = self.bundles["2022"][:2]
        self.history[2]["ids"] = 2
        with self.assertRaisesRegex(ValueError, "Historical inventory"):
            d.build(self.folder, True)
        self.history[2]["ids"] = 1
        (cache / "events.jsonl").write_bytes((public / "events.jsonl").read_bytes()
            + b'\n{"action":"start","online":true}')
        with self.assertRaisesRegex(ValueError, "after closure"):
            d.build(self.folder, True)
        (public / "retrieval.jsonl").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Changed"):
            d.build(self.folder, True)
        self.ranker.assert_not_called()

    def test_overlap_including_dropped_earlier_reviews_prevents_opening(self):
        original = d._year

        def altered(folder, year, previous):
            result = original(folder, year, previous)
            if year == "2022":
                result[2][1].add("protein fixture 26")
            return result

        with patch.object(d, "_year", side_effect=altered), self.assertRaisesRegex(ValueError, "overlap"):
            d.build(self.folder, True)
        self.ranker.assert_not_called()
