"""Internal tests of the page frame and replay. No service required."""
from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch

import deposit_collect as c


class Calendar(TestCase):
    def test_year(self):
        pairs = c.periods()
        self.assertEqual(len(pairs), 72)
        day = date(2026, 1, 1)
        for start, end in pairs:
            self.assertEqual(day.isoformat(), start)
            size = (date.fromisoformat(end)-day).days+1
            self.assertTrue(3 <= size <= 6)
            day += timedelta(days=size)
        self.assertEqual(day, date(2027, 1, 1))
        self.assertEqual(c.SIZE, 900)

    def test_report_capping(self):
        self.assertTrue(c.summaries(c.periods()[0], 5, [1])["capped"])
        self.assertFalse(c.summaries(c.periods()[0], 0, [])["capped"])

    def test_summary_or_attempt_changes(self):
        span = c.periods()[2]
        table = {"plan": "x", "periods": [c.summaries(span, 1, [1])], "trace": []}
        with patch.object(c, "stream", return_value=[(span, 1, ["work"])]), patch.object(c, "verify_data"):
            self.assertEqual(list(c.replay(table)), [(span, "work")])
            with self.assertRaises(ValueError):
                list(c.replay(dict(table, trace=[1])))
            with self.assertRaises(ValueError):
                list(c.replay(dict(table, periods=[c.summaries(span, 2, [1])])))
