"""Synthetic wall-clock checks. No HTTP request is made."""
from unittest import TestCase

from collection_audit import timeline


def intervals():
    return [("attempt1", dict(started="2026-01-02T12:00:00+00:00", ended="2026-01-02T12:00:01+00:00",
                              status="status", http=503)),
            ("attempt2", dict(started="2026-01-02T12:00:11+00:00", ended="2026-01-02T12:00:14+00:00",
                              status="ok")),
            ("attempt3", dict(started="2026-01-02T12:00:16+00:00", ended="2026-01-02T12:00:18+00:00",
                              status="ok"))]


class Receipts(TestCase):
    def test_service_error_and_original_attempt_counts(self):
        result = timeline(intervals())
        self.assertEqual(result["statuses"], {"status": 1, "ok": 2})
        self.assertEqual(result["incomplete"][0]["http"], 503)
        self.assertEqual(result["minimum_us"], 5_000_000)

    def test_overlaps_and_missing_timezone(self):
        for t in ("2026-01-02T12:00:13+00:00", "2026-01-02T12:00:16", "2026-01-02T12:00:20+00:00"):
            rows = intervals()
            rows[2][1]["started"] = t
            self.assertRaises(ValueError, timeline, rows)

    def test_too_close(self):
        cases = intervals()
        cases[1][1]["started"] = "2026-01-02T12:00:01.999999+00:00"
        self.assertRaises(ValueError, timeline, cases)
