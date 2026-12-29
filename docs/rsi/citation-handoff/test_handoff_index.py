"""No network. Dates, split reconciliation and numerical completeness only."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import handoff_index as frame


class Grid(unittest.TestCase):
    def test_leap_and_short_final_window(self):
        for year in frame.YEARS:
            for n in (0, 30000, 61000, 1000000):
                windows = list(frame.windows(year, n))
                self.assertEqual(windows[0][0], date(year, 1, 1))
                self.assertEqual(windows[-1][1], date(year, 12, 31))
                for (_, last), (first, _) in zip(windows, windows[1:]):
                    self.assertEqual(first, last + timedelta(1))
                self.assertTrue(all(0 <= (b - a).days < 10 for a, b in windows))

    def test_parent_and_day_limits(self):
        day = date(2020, 1, 1)
        for a, b, c in [(0, 0, 0), (1000, 0, 0), (1100, 300, 800)]:
            values = iter([a, b, c])
            self.assertEqual(frame.walk(day, day + timedelta(1), lambda *args: next(values)), a)
        values = iter([1300, 800, 400])
        with self.assertRaises(ValueError):
            frame.walk(day, day + timedelta(1), lambda *args: next(values))
        with self.assertRaises(ValueError):
            frame.walk(day, day, lambda *args: 1001)

    def test_public_replay_has_no_cache_dependency(self):
        opening = date(2020, 1, 1)
        label, term, _, token = frame.tag_for(opening, opening)
        events = [dict(query=token, attempt=1, event="start"),
                  dict(query=token, attempt=1, event="ok", digest="x")]
        rows = [{"identity": 0}]
        receipt = [dict(query=token, period=label, count=1, response="x",
                        projection=frame.digest(frame.pack(rows)))]
        with TemporaryDirectory() as folder:
            home = Path(folder)
            def load(path):
                return events if path == frame.EVENTS else receipt
            with patch.multiple(frame, seal=lambda: "locked", lines=load,
                                CACHE=home / "empty", windows=lambda *a: [(opening, opening)]), \
                    patch.object(frame.counts, "read_counts", return_value={2020: 1}):
                self.assertEqual(frame.index(public=True), [])
                with self.assertRaises(ValueError):
                    frame.index()
                frame.CACHE.mkdir()
                path = frame.CACHE / (label + ".json")
                frame.write(path, rows)
                self.assertEqual(frame.index(), rows)
                path.write_bytes(b"[]")
                with self.assertRaises(ValueError):
                    frame.index()
                receipt[0]["count"] += 1
                with self.assertRaises(ValueError):
                    frame.index(public=True)


if __name__ == "__main__":
    unittest.main()
