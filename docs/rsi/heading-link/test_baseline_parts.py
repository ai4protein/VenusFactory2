"""A small inert XML feed and mock HTTP transport. No sockets or private files."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import gzip
import hashlib

import baseline_parts as read

EXAMPLE = b"""<PubmedArticleSet><PubmedArticle><MedlineCitation Status="MEDLINE">
    <PMID>9</PMID><Article><Language>eng</Language>
    <Journal><JournalIssue><PubDate><Year>1995</Year></PubDate></JournalIssue></Journal>
    <ArticleTitle>Never retain this string</ArticleTitle></Article>
    </MedlineCitation></PubmedArticle></PubmedArticleSet>"""


class BaselineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.log = self.folder / "requests.jsonl"
        self.client = read.Reader(self.log)
        self.data = gzip.compress(EXAMPLE)
        self.hex = hashlib.md5(self.data, usedforsecurity=False).hexdigest().encode("ascii")
        self.tries = []

    def test_exact_compact_companion_once(self):
        reader = read.Calendar(self.log)
        with patch.object(
            read.Reader, "once", side_effect=AssertionError("unexpected new request")
        ):
            first = reader.get(181, True)
            self.assertEqual(read.digest(first), read.recovery()[1]["sha256"])
            self.assertEqual(
                read.provider_digest(first, read.name(181)), "990706621dd6b357d7f3fe9c43dea567"
            )
            with self.assertRaises(ValueError):
                reader.get(181, True)
            with self.assertRaises(ValueError):
                read.provider_digest(first, read.name(180))

    def test_auxiliary_file(self):
        name = read.name(4)
        for text in (
            self.hex,
            self.hex + b"  " + name.encode(),
            b"MD5 (" + name.encode() + b") = " + self.hex + b"\n",
        ):
            self.assertEqual(read.provider_digest(text, name), self.hex.decode())
        for text in (self.hex + b"other", b"", self.hex + b" *another.gz"):
            with self.assertRaises(ValueError):
                read.provider_digest(text, name)

    def test_typed_projection_only(self):
        stats, keys = read.pilot(read.articles(self.data))
        self.assertEqual(stats["years"], {"1995": 1})
        self.assertEqual(keys, [read.digest(b"med/9")])
        self.assertNotIn(b"retain", read.pack(dict(stats=stats, keys=keys)))

    def test_truncated_or_bad_format(self):
        for item in [
            self.data[:-2],
            gzip.compress(EXAMPLE[:-20]),
            gzip.compress(b"<books/>"),
            gzip.compress(b"<!ENTITY test>" + EXAMPLE),
        ]:
            with self.assertRaises((ValueError, EOFError, read.ET.ParseError)):
                list(read.articles(item))

    def test_repeated_id(self):
        bad = EXAMPLE.replace(b"</PubmedArticleSet>", EXAMPLE.split(b">", 1)[1])
        with self.assertRaises(ValueError):
            read.pilot(read.articles(gzip.compress(bad)))

    def test_interruption(self):
        with (
            patch.object(read.Reader, "once", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.client.get(1, True)
        self.assertTrue(read.lines(self.log)[-1]["stop"])
        with self.assertRaises(ValueError):
            self.client.get(2, False)

    def test_denial_stop(self):
        with (
            patch.object(
                read.Reader, "once", side_effect=HTTPError("example", 429, "limited", {}, None)
            ),
            self.assertRaises(HTTPError),
        ):
            self.client.get(1, True)
        self.assertTrue(self.client.stopped)
        self.assertEqual(len(read.lines(self.log)), 2)

    def test_no_duplicate_and_checked_projection(self):
        with patch.object(read.Reader, "once", side_effect=[self.hex, self.data]):
            self.client.read(1, self.folder, read.pilot)
        self.assertEqual(len(read.inspect(self.log, [1], self.folder)), 1)
        with self.assertRaises(ValueError):
            self.client.get(1, True)
        read.path(self.folder, 1).write_bytes(b"mismatch")
        with self.assertRaises(ValueError):
            read.inspect(self.log, [1], self.folder)

    def test_bad_checksum_preserved(self):
        with (
            patch.object(read.Reader, "once", side_effect=[self.hex, b"x"]),
            patch.object(read.time, "sleep"),
            self.assertRaises(ValueError),
        ):
            self.client.read(1, self.folder, read.pilot)
        self.assertEqual(read.lines(self.log)[-1]["event"], "rejected")
        self.assertTrue(self.client.stopped)
        self.assertFalse(read.path(self.folder, 1).exists())

    def test_at_most_three_tries(self):
        with (
            patch.object(read.Reader, "once", side_effect=TimeoutError),
            patch.object(read.time, "sleep"),
            self.assertRaises(TimeoutError),
        ):
            self.client.get(1, True)
        self.assertEqual(
            [e["attempt"] for e in read.lines(self.log) if e["event"] == "failure"], [1, 2, 3]
        )
        self.assertTrue(self.client.stopped)
