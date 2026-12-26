"""Offline, synthetic checks of the PMID/title receipt reader."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unicodedata
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from scripts.evidence_lab import operator_titles as t


def dump(doc):
    return (json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False)+"\n").encode()


def digest(data):
    return sha256(data).hexdigest()


def request(ids):
    expr = "SRC:MED AND ("+" OR ".join("EXT_ID:"+key for key in ids)+")"
    form = urlencode(dict(query=expr, pageSize=len(ids), resultType="lite", format="json"))
    return digest(f"POST\n{t.ENDPOINT}\n{form}".encode())


class TitleScreen(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.post = self.folder/"post"
        self.pages = self.post/"pages-private"
        self.pages.mkdir(parents=True)
        # These files cannot serve as trusted imports.
        (self.folder/"cache.py").write_text("raise RuntimeError\n", encoding="utf8")
        self.ids = [str(n) for n in range(1, 11)]
        roster = digest(b"1\n2\n3\n4\n5\n6\n7\n8\n9\n10\n")
        self.roster = self.folder/"roster-private.json"
        self.roster.write_bytes(dump(self.ids))
        requests = [request(self.ids[:5]), request(self.ids[5:])]
        plan = dict(mode="post", endpoint=t.ENDPOINT, resultType="lite", batch_size=5,
                    pages=2, n=10, requests=requests, roster_sha256=roster, sources={},
                    unicode=unicodedata.unidata_version, exclusions=list(t.REASONS))
        pin = digest(dump(plan))
        (self.post/"plan.json").write_bytes(dump(plan))
        (self.post/"lock.json").write_bytes(dump(dict(at="2020-01-01T00:00:00+00:00", plan=pin)))
        self.enterContext(patch.multiple(t, ROSTER=roster, PLAN=pin, POPULATION=10, BATCH=5))
        previous = {sha256(b"alpha word").digest(), sha256(b"b").digest()}
        mgi = {sha256(b"alpha word").digest(), sha256(b"c").digest()}
        self.enterContext(patch.object(t, "_history", return_value=(previous, mgi)))

        pages = [{"1": "Ａlpha_Word", "2": "alpha word", "3": "B", "4": "Ｃ", "5": "Ｏther"},
                 {"6": "other!", "7": "Hi", "8": "..", "9": " Retain__Ａ"}]
        self.events = []
        for n, (page, attempt) in enumerate(((0, 1), (1, 1), (1, 2))):
            start = dict(page=page, attempt=attempt, request=requests[page],
                         at=f"2020-01-01T00:00:{2+15*n:02d}+00:00", requested=5,
                         plan=pin, phase="request")
            end = {**start, "finished": f"2020-01-01T00:00:{4+15*n:02d}+00:00"}
            if n == 1:
                end.update(phase="failure", retryable=True, error="TimeoutError")
            else:
                names = pages[page]
                end.update(phase="success", returned=len(names), projection=digest(dump(names)),
                           status=200, bytes=100, response_sha256=digest(b"fixture"))
                (self.pages/f"{page:04d}.json").write_bytes(dump(dict(receipt=end, titles=names)))
                if not page:
                    (self.post/"first.json").write_bytes(dump(end))
            self.events.extend([start, end])
        self.ledger = self.post/"requests.jsonl"
        self.write_ledger()
        repeated = ["historical_title", "mgi_title", "duplicate_title"]
        omitted = {"1": repeated, "2": repeated, "3": ["historical_title"], "4": ["mgi_title"],
                   "5": ["duplicate_title"], "6": ["duplicate_title"], "8": ["empty_title"],
                   "10": ["not_returned"]}
        excluded = dump(dict(kept=["7", "9"], omitted=omitted))
        (self.post/"exclusions-private.json").write_bytes(excluded)
        self.summary = dict(requested=10, returned=9, nonempty=8, distinct_nonempty=6,
                            duplicate_sets=2, retained=2, pages=2, attempts=3,
                            all_reasons=dict(zip(t.REASONS, (1, 1, 3, 3, 4))),
                            first_reason=dict(zip(t.REASONS, (1, 1, 3, 1, 2))),
                            exclusions_sha256=digest(excluded), retained_sha256=digest(b"7\n9\n"),
                            plan=pin, ledger_sha256=digest(self.ledger.read_bytes()))
        (self.post/"summary.json").write_bytes(dump(self.summary))

    def write_ledger(self):
        self.ledger.write_bytes(b"".join(map(dump, self.events)))

    def test_eligibility_cross_page_collisions_retry_and_missing(self):
        names, summary = t.records(self.folder)
        self.assertEqual({"7": "hi", "9": "retain a"}, names)
        self.assertEqual(self.summary, summary)
        self.assertEqual(summary["requested"], sum(summary["first_reason"].values())+len(names))
        self.assertEqual("strasse a 12", t._normal("Straße__Ａ ①②"))
        self.assertEqual("é", t._normal("e\u0301"))

    def test_reordered_pmid_roster(self):
        self.roster.write_bytes(dump(sorted(self.ids)))
        with self.assertRaisesRegex(ValueError, "PMID roster"):
            t.records(self.folder)

    def test_changed_plan(self):
        (self.post/"plan.json").write_bytes(dump({}))
        with self.assertRaisesRegex(ValueError, "digest"):
            t.records(self.folder)

    def test_ledger_integrity(self):
        for index, key, value, pattern in (
                (1, "returned", 1, "projection"),
                (3, "retryable", False, "terminal failure"),
                (4, "attempt", 1, "Request identity"),
                (4, "request", digest(b"other"), "Request identity"),
                (5, "finished", "2010-01-01T00:00:00+00:00", "Out-of-order")):
            with self.subTest(key=key), patch.dict(self.events[index], {key: value}):
                self.write_ledger()
                with self.assertRaisesRegex(ValueError, pattern):
                    t.records(self.folder)
        self.events.pop()
        self.write_ledger()
        with self.assertRaisesRegex(ValueError, "partial ledger"):
            t.records(self.folder)

    def test_changed_receipts_titles_and_foreign_data(self):
        path = self.pages/"0001.json"
        original = path.read_bytes()
        for field in ("receipt", "titles", "extra"):
            data = json.loads(original)
            if field == "extra":
                data[field] = []
            else:
                data[field]["6"] = "changed"
            path.write_bytes(dump(data))
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "projection"):
                t.records(self.folder)
        path.write_bytes(original)
        (self.pages/"0002.json").write_bytes(dump({}))
        with self.assertRaisesRegex(ValueError, "extraneous"):
            t.records(self.folder)

    def test_changed_exclusion_or_summary(self):
        for name in ("first", "exclusions-private", "summary"):
            path = self.post/(name+".json")
            original = path.read_bytes()
            path.write_bytes(dump({}))
            with self.subTest(name=name), self.assertRaises(ValueError):
                t.records(self.folder)
            path.write_bytes(original)

    def test_duplicate_keys_in_json(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            t._load(b'{"a":0,"a":1}\n')


if __name__ == "__main__":
    unittest.main()
