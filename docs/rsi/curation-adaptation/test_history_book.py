"""A disconnected writing system including reservation and interruption tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os
import unittest

import history_book as h
import issue_turns as i
from test_writing_schedule import make_job, setup

KEY, CLIENT = "7" * 64, "4" * 64


def create(pair):
    job, text = pair
    row = make_job(job, text)
    failed = row["status"] == "failed_delivery"
    return dict(row, receipt=h.sha(job.key.encode()), requested=h.client.MODEL, effort=h.client.EFFORT,
                confirmed_model=False, confirmed_effort=False, issues=["timeout"] if failed else [],
                version="codex-cli 0.0.0", reconnects=2,
                usage=dict(input_tokens=100, output_tokens=15, total_tokens=115, cached_input_tokens=50,
                           reasoning_output_tokens=7),
                source="summed", cost_usd=None, seconds=5.0, input_bytes=len(text.encode()),
                response_chars=None if failed else 22, exit_code=3 if failed else 0, pending=None,
                interruption=None)


class Ledger(unittest.TestCase):
    def test_session(self):
        x = setup()
        start = h.reservation(x, KEY, CLIENT)
        jobs = x.next()
        rows = [create(item) for item in jobs]
        end = h.final(start, rows, CLIENT, [job.key for job, _ in jobs])
        changed = dict(start, plan="0" * 64)
        for a, b, c in [(changed, end, rows), (start, end, rows[::-1]), (start, dict(end, started=[]), rows),
                        (start, dict(end, responses=[]), rows), (start, dict(end, executable=KEY), rows),
                        (start, dict(end, index=2), rows), (start, dict(end, utc="2020-01-01T00:00:00Z"), rows)]:
            with self.assertRaises(ValueError):
                h.reconcile(x, a, b, c, KEY, CLIENT)
            self.assertEqual(x.index, 0)
        h.reconcile(x, start, end, rows, KEY, CLIENT)
        self.assertEqual(x.index, 1)
        with self.assertRaises(ValueError):
            h.reconcile(x, start, end, rows, KEY, CLIENT)
        self.assertEqual(x.index, 1)

    def test_interruptions(self):
        x = setup()
        job, text = x.next()[0]
        missing = h.incomplete(job, text, KEY, None)
        h.validate(missing, job, text, KEY)
        with self.assertRaises(ValueError):
            h.validate(dict(missing, reconnects=0), job, text, KEY)
        n = h.total([missing, create(x.next()[1])])
        self.assertIsNone(n["totals"]["total_tokens"])
        self.assertEqual(n["measured"]["total_tokens"], 115)
        self.assertEqual(n["missing"]["seconds"], 1)
        self.assertEqual(n["missing"]["cost_usd"], 2)
        self.assertTrue(h.cutoff([dict(missing, issues=["explicit_limit"])]))
        self.assertTrue(h.cutoff([dict(missing, issues=["explicit_denial"])]))

    def test_reconcile_unfinished_never_calls(self):
        with TemporaryDirectory() as f, patch.object(h, "home", return_value=Path(f).resolve()):
            x = setup()
            folder = h.location()
            folder.mkdir()
            start = h.reservation(x, KEY, CLIENT)
            (folder / "run.lock").touch()
            h.append(folder / h.EVENTS, start)
            pend = h.destination(x.next()[0][0]).with_suffix(".pending")
            pend.write_bytes(b"unavailable")
            with self.assertRaises(ValueError):
                i.verify(None, x, KEY, CLIENT)
            records = i.verify(None, x, KEY, CLIENT, finish=True)
            self.assertEqual(len(records), 3)
            self.assertTrue(all(z["rule"] is None for z in records))
            self.assertEqual(records[0]["pending"], h.sha(b"unavailable"))
            self.assertTrue(pend.exists())
            retry = setup()
            self.assertEqual(i.verify(None, retry, KEY, CLIENT), records)
            self.assertEqual(x.next(), retry.next())
            pend.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                i.verify(None, setup(), KEY, CLIENT)

    def test_totals(self):
        rows = [create((job, "example")) for group in h.w.batches() for job in group]
        info = h.account(rows)
        self.assertEqual(info["aggregate"]["totals"]["total_tokens"], 156 * 115)
        self.assertEqual(info["aggregate"]["totals"]["reconnects"], 312)
        self.assertEqual([v["n"] for v in info["arms"].values()], [12, 48, 48, 48])
        self.assertEqual([v["n"] for v in info["revisions"].values()], [12, 36, 36, 36, 36])
        self.assertIsNone(info["aggregate"]["totals"]["cost_usd"])
        for bad in [rows[1:], rows[::-1], [*rows[:-1], rows[0]]]:
            with self.assertRaises(ValueError):
                h.account(bad)

    def test_projection(self):
        pair = setup().next()[0]
        row = create(pair)
        h.validate(row, *pair, KEY)
        for x in (dict(row, text="no"), dict(row, receipt="unbound"),
                  dict(row, usage=dict(row["usage"], total_tokens=118)),
                  dict(row, response_chars=10000), dict(row, exit_code=42),
                  dict(row, usage=dict(row["usage"], reasoning_output_tokens=90)),
                  dict(row, cost_usd=-1)):
            with self.assertRaises(ValueError):
                h.validate(x, *pair, KEY)

    def test_phase_boundary(self):
        with TemporaryDirectory() as path:
            folder = Path(path).resolve() / "synthetic"
            only, dest = folder / "only", folder / "dest"
            hook = h.boundary((only,), (dest,), folder / "cases", root=folder)
            for file, mode in ((only, os.O_RDONLY), (dest, os.O_WRONLY), (folder / "cases/client", os.O_RDWR)):
                hook("open", (file, "rb", mode))
            for name in h.UNAVAILABLE + ("anything",):
                for mode in (os.O_RDONLY, os.O_WRONLY):
                    with self.assertRaises(PermissionError):
                        hook("open", (folder / name, "r", mode))
            with self.assertRaises(PermissionError):
                hook("open", (only, "r", os.O_RDWR))
            for event in ("subprocess.Popen", "socket.connect", "socket.getaddrinfo", "os.system"):
                with self.assertRaises(PermissionError):
                    hook(event, ())
