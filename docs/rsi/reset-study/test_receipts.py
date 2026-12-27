"""Simulated crash points. These tests cannot initiate collection."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import check_receipts as c


def encoded(data):
    return (json.dumps(data, separators=(",", ":"), sort_keys=True) + "\n").encode()


class Preflight(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = f = Path(temp.name)
        self.log = f / "metadata.jsonl"
        self.years = range(1990, 1992)
        self.events = []
        for name in ("inputs", "receipts", "sealed"):
            (f / name).mkdir()
        for year in self.years:
            ids = [str(year*10+i) for i in range(3)]
            (f / f"{year}-ids.json").write_bytes(encoded(ids))
            for month in range(13):
                days = [0,31,28,31,30,31,30,31,31,30,31,30,31]
                date = str(year) if not month else f"{year}/{month:02d}/01:{year}/{month:02d}/{days[month]}"
                source = dict(period=date, total=3, ids=ids if month else [])
                (f / f"{year}-{month:02d}.json").write_bytes(encoded(source))
        searches, self.pages = c.schedule(f, self.years, 2)
        for key, checksum in searches:
            self.event("esearch", key, checksum)
        self.sync()

    def event(self, kind, key, projected=None):
        e = dict(at="2026-06-01T12:00:00+00:00", endpoint=kind, request=key, attempt=1)
        if projected is None:
            e.update(error="IncompleteRead", status=None)
        else:
            e.update(response="f"*64, projected=projected)
        self.events.append(e)

    def sync(self):
        self.log.write_bytes(b"".join(encoded(e) for e in self.events))

    def complete(self, i):
        key, name, ids = self.pages[i]
        self.event("efetch", key, "1"*64)
        self.sync()
        inputs = encoded([dict(id=value) for value in ids])
        ticket = dict(request=key, inputs=c.digest(inputs), sealed="c"*64, projected="1"*64)
        (self.folder / "inputs" / name).write_bytes(inputs)
        (self.folder / "receipts" / name).write_bytes(encoded(ticket))
        (self.folder / "sealed" / name).write_bytes(b"opaque dummy")

    def manifest(self, year):
        hashes = {p.name:c.digest(p.read_bytes()) for p in (self.folder / "receipts").glob(f"{year}-*")}
        (self.folder / f"{year}-pages.json").write_bytes(encoded(hashes))

    def run_check(self):
        original = Path.open
        def guarded(path, mode="r", *args, **kwargs):
            self.assertNotIn("sealed",path.parts)
            self.assertEqual(mode, "rb")
            return original(path,mode,*args,**kwargs)
        with patch.object(Path,"open",guarded):
            return c.audit(self.folder, self.years, 2)

    def test_requires_caller_confirmation_before_io(self):
        with patch.object(c,"audit",side_effect=AssertionError("unexpected I/O")):
            with self.assertRaisesRegex(c.UnsafeRestart,"termination"):
                c.check_receipts(self.folder)

    def test_valid_prefix_and_retry(self):
        self.assertEqual(self.run_check()["verified_pages"],0)
        self.complete(0)
        self.event("efetch",self.pages[1][0])
        self.sync()
        self.assertTrue(self.run_check()["pending_retry"])
        self.complete(1)
        partial = self.run_check()
        self.assertEqual(partial["failed_attempts"],1)
        self.assertEqual(partial["next_page"],self.pages[2][1])
        self.manifest(1990)
        self.complete(2)
        self.complete(3)
        self.manifest(1991)
        done = self.run_check()
        self.assertEqual(done["verified_pages"],4)
        self.assertFalse(done["sealed_contents_checked"])
        self.assertIsNone(done["next_page"])

    def test_success_before_page_commit(self):
        self.event("efetch", self.pages[0][0], "1"*64)
        self.sync()
        with self.assertRaisesRegex(c.UnsafeRestart,"orphaned"):
            self.run_check()

    def test_unmatched_file(self):
        (self.folder / "sealed" / "tmp").write_bytes(b"x")
        with self.assertRaisesRegex(c.UnsafeRestart,"unmatched"):
            self.run_check()

    def test_empty_sealed_file(self):
        self.complete(0)
        (self.folder / "sealed" / self.pages[0][1]).write_bytes(b"")
        with self.assertRaisesRegex(c.UnsafeRestart,"empty sealed"):
            self.run_check()

    def test_repeated_success(self):
        self.complete(0)
        self.complete(0)
        with self.assertRaisesRegex(c.UnsafeRestart,"duplicate"):
            self.run_check()

    def test_reordered_or_unresolved_request(self):
        self.event("efetch", self.pages[0][0])
        self.complete(1)
        with self.assertRaisesRegex(c.UnsafeRestart,"out-of-order"):
            self.run_check()

    def test_input_binding(self):
        self.complete(0)
        (self.folder / "inputs" / self.pages[0][1]).write_bytes(b"[]\n")
        with self.assertRaisesRegex(c.UnsafeRestart,"changed anonymous"):
            self.run_check()

    def test_changed_ticket(self):
        self.complete(0)
        self.events[-1]["projected"] = "2"*64
        self.sync()
        with self.assertRaisesRegex(c.UnsafeRestart,"receipt binding"):
            self.run_check()

    def test_manifest_premature(self):
        self.complete(0)
        self.manifest(1990)
        with self.assertRaisesRegex(c.UnsafeRestart,"partial"):
            self.run_check()

    def test_missing_earlier_manifest(self):
        for i in range(3):
            self.complete(i)
        with self.assertRaisesRegex(c.UnsafeRestart,"missing earlier"):
            self.run_check()

    def test_truncated_log(self):
        self.log.write_bytes(self.log.read_bytes()[:-1])
        with self.assertRaisesRegex(c.UnsafeRestart,"incomplete"):
            self.run_check()
