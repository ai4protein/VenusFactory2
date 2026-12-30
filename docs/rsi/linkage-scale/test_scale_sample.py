"""Guard the new schedule and test acquisition without network traffic."""

from pathlib import Path
from math import comb
import unittest
from unittest.mock import patch
import tempfile
import scale_sample as study


class Schedule(unittest.TestCase):
    def test_no_overlap(self):
        self.assertEqual(study.GRID, tuple(i for i in range(224, 557) if i % 2 and i != 359))
        self.assertEqual(len(study.GRID), 165)
        self.assertFalse(set(study.GRID) & (set(study.b.PILOT) | set(study.first.GRID)))
        self.assertNotEqual(study.DIRECTORY, study.first.DIRECTORY)

    def test_coverage(self):
        def coverage(n, p):
            return sum(comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(8, n + 1))

        for p in (0.01, 0.025, 0.05, 0.075, 0.1):
            values = [f"{coverage(n, p):.6f}" for n in (80, 320)]
            self.assertIn(
                f"| {p * 100:.1f}% | {values[0]} | {values[1]} |",
                (study.ROOT / "SAMPLE.md").read_text(),
            )

    def test_old_guard(self):
        for path in (
            study.b.PRIVATE / "blinding" / "teacher.json",
            study.OLD / "early.json",
            study.OLD / "design_04.jsonl",
            study.b.PRIVATE / "foo" / ".." / "blinding" / "order.json",
        ):
            self.assertRaises(PermissionError, study.protect, "open", (str(path), "r"))
        for p in (
            study.OLD / "panels.json",
            study.OLD / "capacity.json",
            study.first.DIRECTORY / "field",
        ):
            study.protect("open", (str(p), "rb"))
        study.protect("open", (12, "r"))

    def test_previous_sources(self):
        book = study.historical_sources()
        self.assertEqual(len(book), 87)
        self.assertTrue(all(len(s) == 64 for s in book))
        self.assertEqual(study.preflight()["excluded"], study.digest(study.pack(sorted(book))))

    def test_reused_content_and_partial(self):
        fake = dict(source=next(iter(study.historical_sources())))
        with (
            patch.object(study, "historical_sources", return_value={fake["source"]}),
            patch.object(study.first, "layout", return_value=[fake]) as call,
        ):
            self.assertRaises(ValueError, study.layout, None, None, True, False)
            call.assert_called_once_with(None, None, True, False, study.GRID)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "log"
            f.write_text("")
            self.assertEqual(study.layout(f, d, False, False), [])
            self.assertRaises(ValueError, study.layout, f, d, True, False)

    def test_wrong_pin_and_lock(self):
        with patch.object(study, "seal", return_value="actual"):
            self.assertRaises(ValueError, study.collect, "different")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad"
            p.write_bytes(b"{}")
            with patch.object(study, "LOCK", p):
                self.assertRaises(ValueError, study.seal)

    def test_no_unexpected_private_files(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            p = folder / "unlisted"
            p.write_bytes(b"")
            self.assertRaises(ValueError, study.layout, p, folder, False, True)


if __name__ == "__main__":
    unittest.main()
