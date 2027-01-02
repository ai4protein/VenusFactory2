"""Exercise the study file boundary using an empty temporary folder."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from source import SUBJECTS, sha
import alert_evaluate as stage
from alert_inputs import Entry


class Review(TestCase):
    def test_stages_forbid_later_dates_and_corpus(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for name in ("bind", "project", "replay", "score"):
                guard = stage.Boundary(root, name)
                for file in ("roster.local", "targets.local", "pages/complete.json", "messages_g1.json"):
                    self.assertRaises(PermissionError, guard, "open", (root/file, "r", 0))
                if name == "bind":
                    self.assertRaises(PermissionError, guard, "open", (root/"support.local", "r", 0))
                else:
                    guard("open", (root/"support.local", "r", 0))
                if name != "score":
                    self.assertRaises(ValueError, guard.unlock, {})
                self.assertRaises(PermissionError, guard, "socket.connect", ())

    def test_forecast_size_and_hash_must_match_before_unlock(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root/"forecasts.jsonl").write_bytes(b"abcdef")
            boundary = stage.Boundary(root, "score")
            for raw in (b"abc", b"abcdeg"):
                self.assertRaises(ValueError, boundary.unlock, dict(bytes=len(raw), digest=sha(raw)))
                self.assertRaises(PermissionError, boundary, "open", (root/"targets.local", "r", 0))
            boundary.unlock(dict(bytes=6, digest=sha(b"abcdef")))
            boundary("open", (root/"targets.local", "r", 0))
            self.assertRaises(ValueError, boundary.unlock, {})

    def test_replay_mismatch_prevents_score(self):
        with TemporaryDirectory() as directory:
            guard = stage.Boundary(Path(directory).resolve(), "score")
            with (patch.object(stage, "certified", side_effect=ValueError("changed record")),
                  patch.object(guard, "unlock", side_effect=AssertionError)):
                self.assertRaises(ValueError, stage.evaluate, guard, "0"*64, False)

    def test_both_fields_and_failure_to_link(self):
        a, b = SUBJECTS
        rows = [Entry(a, 0, 0, "one", None), Entry(b, 0, 29, "two", None)]
        values = {"one": [a, "2022-07-01", 5, 180, 0], "two": [b, "2024-12-31", 9, 145, 1]}
        dates = dict(one=[[1, a, "2022-07-01"], [2, b, "2022-07-20"]],
                     two=[[1, b, "2024-12-31"], [2, b, "2025-06-29"]])
        self.assertEqual(stage.flags(rows, values, dates), [0, 1])
        dates["two"][-1][-1] = "2025-06-30"
        self.assertEqual(stage.flags(rows, values, dates), [0, 0])
        self.assertRaises(ValueError, stage.flags, rows[:-1], values, dates)
        rows[0] = replace(rows[0], period=1)
        self.assertRaises(ValueError, stage.flags, rows, values, dates)
