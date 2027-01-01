"""Synthetic metadata and mocked HTTP only."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

from scripts.evidence_lab import review_archive as archive
from scripts.evidence_lab.attribution_corpus import _normal


class Response(BytesIO):
    status = 200


def reply(titles):
    entries = [f"<PubmedArticle><MedlineCitation><PMID>{key}</PMID><Article>"
               f"<ArticleTitle>{value}</ArticleTitle></Article></MedlineCitation></PubmedArticle>"
               for key, value in titles.items()]
    return Response(("<PubmedArticleSet>"+"".join(entries)+"</PubmedArticleSet>").encode())


class ReviewArchiveTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name) / "review"
        self.folder.mkdir()
        self.path = self.folder / archive.FILENAME
        self.raw = b"1\t[]\t1\n2\t[]\t0\n"
        self.pin(self.raw)

    def pin(self, raw):
        patcher = patch.multiple(archive, SHA256=sha256(raw).hexdigest(), SIZE=len(raw),
                                 RECORDS=len(raw.splitlines()))
        patcher.start()
        self.addCleanup(patcher.stop)

    def events(self):
        return [json.loads(line) for line in (self.folder / "requests.jsonl").read_bytes().splitlines()]

    def test_failed_and_successful_requests_are_preserved(self):
        with (patch.object(archive, "urlopen", side_effect=[URLError("offline"), Response(self.raw)]) as call,
              patch.object(archive.time, "sleep")):
            archive.fetch(self.folder)
            archive.fetch(self.folder)
            self.assertEqual(call.call_count, 2)
            self.assertEqual([args.args[0] for args in call.call_args_list], [archive.URL]*2)
        self.assertEqual(self.path.read_bytes(), self.raw)
        first, second = self.events()
        self.assertEqual((first["error"], second["status"]), ("URLError", 200))
        self.assertEqual(second["sha256"], archive.SHA256)
        self.path.write_bytes(b"changed")
        with patch.object(archive, "urlopen", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "digest"):
                archive.fetch(self.folder)
        self.assertEqual(self.path.read_bytes(), b"changed")

    def test_reject_corruption_and_respect_denials(self):
        refused = HTTPError(archive.URL, 403, "access denied", {}, None)
        self.addCleanup(refused.close)
        with patch.object(archive, "urlopen", side_effect=refused) as call:
            with self.assertRaises(HTTPError):
                archive.fetch(self.folder)
            self.assertEqual(call.call_count, 1)
        with patch.object(archive, "urlopen", return_value=Response(b"!"*len(self.raw))):
            with self.assertRaisesRegex(ValueError, "digest"):
                archive.fetch(self.folder)
        self.assertFalse(self.path.exists())
        self.assertEqual([x["error"] for x in self.events()], ["HTTPError", "ValueError"])

    def test_uses_only_first_and_last_column_and_requires_unique_binary_labels(self):
        for raw in (b"0\t[]\t1", b"02\t[]\t0", b"3\t[]\t2", b"4\t[]\t1\t0",
                    b"4\t[]\t1\n4\t[]\t1", b"5\t[]\t1\n5\t[]\t0"):
            self.pin(raw)
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                archive._labels(self.folder)
        raw = b'1\t\xff\t1\n2\t[]\t0\n3\t{"text":"excluded"}\t1'
        self.pin(raw)
        self.path.write_bytes(raw)
        self.assertEqual(archive._labels(self.folder), {"1": 1, "2": 0, "3": 1})

    def test_real_projection_only_keeps_titles_and_reports_absent_or_empty(self):
        raw = self.raw + b"3\t[]\t1\n"
        self.pin(raw)
        self.path.write_bytes(raw)
        xml = b"""<PubmedArticleSet>
        <PubmedArticle><MedlineCitation><PMID>1</PMID><Article>
        <ArticleTitle>A <i>Mixed</i> Title.</ArticleTitle>
        <Abstract>private</Abstract></Article></MedlineCitation></PubmedArticle>
        <PubmedArticle><MedlineCitation><PMID>2</PMID><Article>
        <ArticleTitle>!</ArticleTitle></Article></MedlineCitation></PubmedArticle>
        </PubmedArticleSet>"""
        with (patch.object(archive.api, "urlopen", return_value=Response(xml)) as call,
              patch.object(archive.time, "sleep") as delay):
            archive.fetch_titles(self.folder)
            archive.fetch_titles(self.folder)
            self.assertEqual(call.call_count, 1)
            self.assertEqual([args.args[0] for args in delay.call_args_list], [.4, .65])
        self.assertEqual(archive.all_titles(self.folder), {"1": "a mixed title", "2": "", "3": ""})
        page = self.folder / "titles/0000.json"
        self.assertNotIn(b"private", page.read_bytes())
        missing = self.folder / "missing.json"
        self.assertEqual(json.loads(missing.read_bytes()), dict(absent=["3"], empty=["2"]))
        original = missing.read_bytes()
        missing.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Missing-title"):
            archive.all_titles(self.folder)
        missing.write_bytes(original)
        page.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "digest"):
            archive.all_titles(self.folder)
        (self.folder / "pages.json").write_bytes(archive.api.encoded({"0000.json":sha256(b"{}").hexdigest()}))
        with self.assertRaisesRegex(ValueError, "projection"):
            archive.all_titles(self.folder)

    def test_resume_single_worker_batches_in_numeric_id_order(self):
        raw = b"".join(f"{p}\t[]\t0\n".encode() for p in range(151, 0, -1))
        self.pin(raw)
        self.path.write_bytes(raw)
        first = {str(i): f"Item {i}" for i in range(1, 151)}
        failure = HTTPError(archive.api.HOST, 403, "test interruption", {}, None)
        self.addCleanup(failure.close)
        with (patch.object(archive.api, "urlopen", side_effect=[reply(first), failure]) as calls,
              patch.object(archive.time, "sleep")):
            with self.assertRaises(HTTPError):
                archive.fetch_titles(self.folder)
            ids = [parse_qs(urlparse(call.args[0]).query)["id"][0] for call in calls.call_args_list]
            self.assertEqual(ids, [",".join(first), "151"])
        self.assertFalse((self.folder / "pages.json").exists())
        with (patch.object(archive.api, "urlopen", return_value=reply({"151":"Item 151"})) as call,
              patch.object(archive.time, "sleep")):
            archive.fetch_titles(self.folder)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(parse_qs(urlparse(call.call_args.args[0]).query)["id"], ["151"])
        self.assertEqual(len(archive.all_titles(self.folder)), 151)

    def test_alias_elimination_includes_prior_records_and_rows_are_blindly_ordered(self):
        raw = b"".join(f"{p}\t[]\t{p%2}\n".encode() for p in range(1, 11))
        self.pin(raw)
        self.path.write_bytes(raw)
        titles = {"1": "Shared Name", "2": "shared-name", "3": "Older title",
                  "4": "Alias A", "5": "alias-a", "6": "!", "7": "Item seven",
                  "8": "Another work", "10": "Final publication"}
        with (patch.object(archive.api, "urlopen", return_value=reply(titles)),
              patch.object(archive.time, "sleep")):
            archive.fetch_titles(self.folder)
        with (patch.object(archive, "_history", return_value=({"1"}, {"older title"}, {})),
              patch.object(archive.api, "fetch", side_effect=AssertionError),
              patch.object(archive, "urlopen", side_effect=AssertionError)):
            rows, meta = archive.prepare(self.folder)
            self.assertEqual(archive.historical(self.folder), ({"1"}, {"older title"}))
        self.assertEqual(meta["removed"], dict(prior_id=1, missing=2, prior_title=1, alias=3))
        self.assertEqual(meta["eligible"], 3)
        expected = [("7", "item seven", 1), ("8", "another work", 0), ("10", "final publication", 0)]
        expected.sort(key=lambda r: sha256(("vf-review-triage-order|"+r[0]).encode()).hexdigest())
        self.assertEqual(rows, expected)
        self.assertNotIn("item seven", json.dumps(meta))
        self.assertEqual(archive.all_titles(self.folder)["9"], "")

    def test_history_uses_all_passage_ids_and_available_titles(self):
        cached = self.folder.parent / "passage-validation"
        (cached / "titles").mkdir(parents=True)
        hashes = {}
        for (name, _), ids in zip(archive.passage.SOURCES.values(),
                                  ([1, 2, 3, 4], [3, 5, 6]), strict=True):
            raw = b"".join(f"101 {i} ignored\n".encode() for i in ids)
            if 2 in ids:
                raw += b"102 2 ignored\n"
            (cached / name).write_bytes(raw)
            hashes[name] = sha256(raw).hexdigest()
        page = {"3": "Old", "4": "old", "5": "Excluded!", "6": ""}
        data = json.dumps(page).encode()
        (cached / "titles/0000.json").write_bytes(data)
        pages = {"0000.json": sha256(data).hexdigest()}
        (cached / "pages.json").write_text(json.dumps(pages), encoding="utf8")
        normalized = {k: _normal(v) for k,v in page.items()}
        with (patch.object(archive.passage, "HASHES", hashes),
              patch.object(archive.passage, "_history", return_value=({"1"}, {"prior"}, {})),
              patch.object(archive, "PAGES", archive.passage._digest(pages)),
              patch.object(archive, "TITLES", archive.passage._digest(normalized))):
            ids, names = archive.historical(self.folder)
            self.assertEqual(ids, set("123456"))
            self.assertEqual(names, {"prior", "old", "excluded"})
            (cached / name).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Changed passage"):
                archive.historical(self.folder)


if __name__ == "__main__":
    unittest.main()
