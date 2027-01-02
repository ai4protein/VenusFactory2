"""Acquisition tests use invented lists, a virtual clock and temporary files only."""
from collections import Counter
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import acquire as a


class SimulatedClock:
    def __init__(self):
        self.seconds = 2000000000
        self.waited = []

    def time(self):
        return self.seconds

    def sleep(self, value):
        self.waited.append(value)
        self.seconds += value

    def instant(self):
        return a.datetime.fromtimestamp(self.seconds, a.timezone.utc).isoformat()


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.clock = SimulatedClock()
        for obj, name, other in ((a, "time", self.clock), (a, "instant", self.clock.instant),
                                 (a.os, "fsync", lambda fd: None)):
            p = patch.object(obj, name, other)
            p.start()
            self.addCleanup(p.stop)

    def test_invalid_admission_blocks_first_read(self):
        archive = self.base/"archive"
        archive.mkdir()
        for meta in (dict(admitted=False, failures=["case"]), dict(admitted=True, failures=["case"]),
                     dict(admitted=True, failures=[])):
            raw = a.encoded(meta)
            gate = self.base/"admission.json"
            gate.write_bytes(raw)
            key = "0"*64 if not meta["failures"] else a.digest(raw)
            with patch.object(a, "download", side_effect=AssertionError("network")):
                with self.assertRaisesRegex(ValueError, "Admission"):
                    a.run(archive, gate, key, True)
            self.assertEqual(list(archive.iterdir()), [])

    def test_bad_keys_and_dates(self):
        for value in (b"1\n1\n", b"", b"0\n", b" 091 ", b"a\n", b"\n1", b"12.5", b"1\n\n2"):
            with self.assertRaises(ValueError):
                a.identifiers(value)
        self.assertEqual(a.identifiers(b"10\r\n 2 \r\n"), {"2", "10"})
        self.assertEqual(a.retry_after({"Retry-After": "14"}), 14)
        self.assertEqual(a.retry_after({"Retry-After": "Wed, 18 May 2033 03:33:29 GMT"}), 10)
        self.assertIsNone(a.retry_after({"Retry-After": "malformed"}))
        with self.assertRaises(ValueError):
            a.when("2030-09-06")

    def test_http_limits(self):
        for status, wait in ((503, 8), (429, 8), (404, None), (302, None)):
            with patch.object(a, "build_opener") as make:
                err = HTTPError(a.MED, status, "fixture", {"Retry-After": "8"}, io.BytesIO())
                make.return_value.open.side_effect = err
                self.assertEqual(a.download(a.MED+"test", 8), ("http_"+str(status), wait, b""))
        with self.assertRaises(ValueError):
            a.download("https://example.invalid/unrelated", 8)
        with self.assertRaises(ValueError):
            a.path(self.base, "../elsewhere")

    def test_failed_attempts_and_interruption(self):
        for status, wait, expected in (("http_503", 0, 4), ("tls", None, 1),
                                       ("http_404", None, 1), ("invalid_size", None, 1)):
            base = self.base/status
            base.mkdir()
            calls = []

            def unavailable(url, limit):
                calls.append(url)
                return status, wait, b""

            for _ in range(2):
                with self.assertRaisesRegex(ValueError, "Unavailable"):
                    a.files(base, unavailable)
                self.assertEqual(len(calls), expected)
                self.assertEqual(len(list(base.iterdir())), 2*expected)
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            a.files(self.base, lambda *_: self.fail_interrupted())
        with self.assertRaisesRegex(ValueError, "Missing"):
            a.files(self.base, lambda *_: self.fail("never repeat a reserved request"))

    def fail_interrupted(self):
        raise RuntimeError("interrupted")

    def test_end_to_end_and_corruption(self):
        opened = Counter()
        stamps = []

        def reply(url, maximum):
            def span(i, n):
                return "".join(str(x)+"\n" for x in range(i, i+n)).encode()

            opened[url] += 1
            stamps.append(self.clock.time())
            if len(stamps) == 1:
                return "http_429", 25, b""
            if url.endswith("Train.txt"):
                body = span(1, 450)
            elif url.endswith("Test.txt"):
                body = span(451, 100)
            elif url.startswith(a.SOURCE+"Corpus/"):
                body = b"<?xml?><document/>"
            elif url.endswith(".gz"):
                body = b"\x1f\x8b"
            else:
                segment = url.rsplit("_", 1)[1][:-4]
                body = span(*{"all": (1, 4392), "trng": (1, 2600),
                              "dev": (2601, 900), "test": (3501, 892)}[segment])
            self.assertLess(len(body), maximum)
            return "ok", 0, body

        with patch.object(a, "download", side_effect=AssertionError("network")):
            names, report = a.files(self.base, reply)
            self.assertEqual(len(opened), 557)
            self.assertEqual(report["attempts"], 558)
            self.assertEqual(report["status"], {"http_429": 1, "ok": 557})
            self.assertGreaterEqual(stamps[1]-stamps[0], 25)
            self.assertGreaterEqual(min(b-a for a, b in zip(stamps, stamps[1:])), 2)
            self.assertEqual(names, {f.name for f in self.base.iterdir()})
            self.assertEqual(a.files(self.base), (names, report))
            self.assertEqual(a.files(self.base, reply), (names, report))
            self.assertEqual(len(stamps), 558)
            hit = self.base/"a000.xml"
            hit.write_bytes(hit.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                a.files(self.base, reply)
            self.assertEqual(len(stamps), 558)
            ticket = self.base/"train.lst.try1.json"
            rec = json.loads(ticket.read_bytes())
            rec["retry"] = 250
            ticket.write_bytes(a.encoded(rec))
            with self.assertRaises(ValueError):
                a.files(self.base, reply)


if __name__ == "__main__":
    unittest.main()
