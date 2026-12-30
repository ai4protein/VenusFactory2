"""Synthetic calendar recovery tests. Do not open the actual literature mirror."""

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import handoff_years as y
from transport import digest, pack, write


def failures(q, code=500):
    events = []
    for i in (1, 2, 3):
        events.extend(
            [
                dict(event="start", attempt=i, query=q),
                dict(event="failed", attempt=i, query=q, error="HTTPError", status=code),
            ]
        )
    return events


class Calendar(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.days = [(date(2024, 2, k),) * 2 for k in (1, 2)]
        hook = patch.object(y.original, "grid", return_value=self.days)
        hook.start()
        self.addCleanup(hook.stop)
        self.keys = [y.tag_for(*part)[-1] for part in self.days]
        self.pages = []
        for day in self.days:
            label, _, _, q = y.tag_for(*day)
            stub = [{"date": day[0].isoformat()}]
            self.pages.append(
                dict(
                    period=label,
                    query=q,
                    response=digest(b"nothing"),
                    projection=digest(pack(stub)),
                    count=1,
                    withheld=0,
                )
            )

    def save(self, count=2):
        for day, page in zip(self.days[:count], self.pages[:count], strict=True):
            write(self.dir / (page["period"] + ".json"), [{"date": day[0].isoformat()}])

    def read(self, n=2, stop=None, block=None):
        return y.read_set(
            {2024: n},
            self.pages if not stop else self.pages[:1],
            self.dir,
            block or set(),
            stop,
            False,
        )

    def test_all_days(self):
        self.save()
        data, values, seen = self.read()
        self.assertEqual(data["2024"], dict(covered=2, annual=2, complete=True, pages=2))
        self.assertTrue(all(not x["calendar"] and not x["withheld"] for x in values))
        self.assertEqual(seen, set(self.keys))

    def test_tail_locks_all_days(self):
        self.save(1)
        report, rows, seen = self.read(stop=self.keys[-1])
        self.assertFalse(report["2024"]["complete"])
        self.assertEqual(report["2024"]["covered"], 1)
        self.assertTrue(rows[0]["withheld"] and rows[0]["calendar"])
        self.assertEqual(seen, set(self.keys))

    def test_no_duplicate_hash(self):
        self.save()
        with self.assertRaises(ValueError):
            self.read(block={self.keys[1]})

    def test_terminal_must_be_exactly_three_server_failures(self):
        self.assertEqual(y.verify_ledger(failures("name"), [], "name"), {"name"})
        for status in (400, 401, 403, 410, 429, 600, None):
            with self.assertRaises(ValueError):
                y.termination(failures("name", status))
        bad = failures("name")
        bad[-2]["query"] = "other"
        for events in (bad, failures("q")[:-2], failures("q") * 2):
            with self.assertRaises(ValueError):
                y.verify_ledger(events, [], "q")

    def test_missing_page_is_not_an_incomplete_year(self):
        with self.assertRaises(ValueError):
            y.read_set({2024: 2}, self.pages[:1], self.dir, set(), None, True)

    def test_bad_annual_total(self):
        self.save()
        with self.assertRaises(ValueError):
            self.read(n=3)

    def test_identifiers_match_projection(self):
        self.save()
        self.pages[0]["projection"] = digest(b"changed")
        with self.assertRaises(ValueError):
            self.read()

    def test_unidentified_failure_never_censors(self):
        self.save(1)
        with self.assertRaises(ValueError):
            self.read(stop="another")

    def test_no_overwrite_of_uncommitted_projection(self):
        self.save(1)
        with patch.object(y, "CACHE", self.dir):
            with self.assertRaises(ValueError):
                y.receive(None, *self.days[0])

    def test_no_network_for_past_years(self):
        with self.assertRaises(ValueError):
            y.receive(None, date(2023, 10, 13), date(2023, 10, 17))


if __name__ == "__main__":
    unittest.main()
