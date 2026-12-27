"""Adversarial fixtures for the independent sample audit."""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import screen_checks as guard
import grouping as g
from test_grouping import row, history


def attempt(n, dt, good=True, q="1"):
    base = datetime(2026, 12, 27, tzinfo=timezone.utc)
    r = dict(topic="enzyme", year=2018, size=12, attempt=n, plan=guard.source.MASK,
             utc=(base + timedelta(seconds=dt)).isoformat(), query=q*64)
    if good:
        r.update(status=200, response="b"*64, projection="c"*64, seal="d"*64, bytes=1)
    else:
        r.update(status=400, failure="HTTPError")
    return r


class Receipts(unittest.TestCase):
    def setUp(self):
        self.log = [attempt(1, 0, False), attempt(2, .8), attempt(1, 2, q="2")]
        self.sizes = [("enzyme", 2018, 12)] * 2

    def bad(self, rows):
        with self.assertRaises(ValueError):
            guard.check_log(rows, self.sizes)

    def test_retries(self):
        guard.check_log(self.log, self.sizes, ["1"*64, "2"*64])
        with self.assertRaises(ValueError):
            guard.check_log(self.log, self.sizes, ["2"*64, "1"*64])
        for rows in (self.log[1:], self.log[:-1], self.log[:2]+self.log, self.log[::-1],
                     [attempt(i, i, False) for i in range(1, 5)] + self.log):
            self.bad(rows)

    def test_mutations(self):
        for changed in (dict(utc=attempt(2, .79999)["utc"]), dict(utc="2026-12-27T00:00:01"),
                        dict(plan="2"*64), dict(query="2"*64), dict(size=11), dict(year=2019),
                        dict(topic="peptide"), dict(attempt=1), dict(attempt=2.0), dict(status=400),
                        dict(seal="0"), dict(projection="p"*64), dict(response=""), dict(text="x")):
            rows = deepcopy(self.log)
            rows[1].update(changed)
            self.bad(rows)
        for changed in (dict(status=403), dict(status=429), dict(response="e"*64)):
            rows = deepcopy(self.log)
            rows[0].update(changed)
            self.bad(rows)

    def test_bind(self):
        hist = ([{"1"} for _ in range(5)], {b"p"}, {"w"}, {"s"})
        with TemporaryDirectory() as d, patch.object(guard.commitments, "PUBLIC", Path(d)/"fixture"):
            with self.assertRaises(ValueError):
                guard.bind(hist)
            guard.commitments.PUBLIC.write_bytes(guard.wire(guard.commitments.snapshot(hist)))
            self.assertEqual(len(guard.bind(hist)), 64)
            hist[0][-1].remove("1")
            hist[0][-1].add("2")
            with self.assertRaises(ValueError):
                guard.bind(hist)


class Ownership(unittest.TestCase):
    def setUp(self):
        self.rows = {str(i):row(i) for i in range(1, 3)}
        self.p, self.s = g.plan(self.rows, history())

    def test_within_block(self):
        guard.disjoint(self.rows, self.p, self.s)
        guard.flow(self.rows, history(), self.s)
        for k in ("authors", "title", "abstract", "dois"):
            rows = deepcopy(self.rows)
            rows["1"][2][k] = rows["2"][2][k]
            with self.assertRaises(ValueError):
                guard.disjoint(rows, self.p, self.s)

    def test_within_journal(self):
        self.rows["1"][2]["journal"] = self.rows["2"][2]["journal"]
        self.rows["1"][2]["authors"] = self.rows["2"][2]["authors"]
        parts, stats = g.plan(self.rows, history())
        audit = guard.disjoint(self.rows, parts, stats)
        self.assertEqual(audit["observed_author_keys"], 1)
        self.assertEqual(audit["unique_records"], 2)
        stats["domains"]["antibody"]["sample"]["eligible"] = True
        with self.assertRaises(ValueError):
            guard.disjoint(self.rows, parts, stats)

    def test_missing_block(self):
        self.s["domains"]["antibody"]["sample"]["groups"] = 1
        with self.assertRaises(ValueError):
            guard.disjoint(self.rows, self.p, self.s)


if __name__ == "__main__":
    unittest.main()
