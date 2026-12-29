"""Synthetic fixtures for the independent flow audit. No historical articles or positions."""

from copy import deepcopy
from itertools import combinations
import unittest
import json

import scale_flow as a
from transport import pack, digest


def split():
    def wave(n):
        offset = 20 + 96 * n
        return dict(
            learn=[list(range(i, i + 4)) for i in range(offset, offset + 16, 4)],
            assess=list(range(offset + 16, offset + 96)),
        )

    return dict(
        fit=list(range(20)),
        waves=[wave(i) for i in range(4)],
        fifth=wave(4),
        support=[list(range(i, i + 6)) for i in range(500, 524, 6)],
        target=list(range(524, 820)),
    )


def recorded():
    lines = []
    labels = tuple(range(225, 427, 2))
    for part in labels:
        name = f"pubmed26n{part:04}.xml.gz"
        for item in (name + ".md5", name):
            for event in ("start", "received"):
                lines.append(pack(dict(event=event, item=item, utc="2026-12-29T15:28:00Z")))
        lines.append(
            pack(
                dict(
                    event="recorded",
                    part=part,
                    summary={"records": 30000},
                    utc="2026-12-29T15:22:00Z",
                )
            )
        )
    break_event = dict(
        ledger=digest(b"".join(lines[:500])),
        lock="mark",
        count=100,
        error="ValueError: storage reserve",
        observed_utc="2026-12-29T15:23:00Z",
        at_utc="2026-12-29T15:25:00+00:00",
        last_part=423,
        next_part=425,
        repeated_requests=0,
        min=2560 * 1024**2,
        free_at_resume=3000 * 1024**2,
    )
    return break_event, labels, lines


class Review(unittest.TestCase):
    def test_bounds_are_attainable(self):
        for m in range(1, 10):
            for p in range(m + 1):
                for n in range(1, m + 1):
                    sums = [sum(x < p for x in group) for group in combinations(range(m), n)]
                    self.assertEqual(a.bounds(m, p, n), [min(sums), max(sums)])
        self.assertEqual(a.bounds(320, 154, 296), [130, 154])
        for args in ((0, 0, 0), (3, 4, 1), (3, -1, 1), (1, 1, 2), (True, 1, 1)):
            with self.assertRaises(ValueError):
                a.bounds(*args)

    def test_usage(self):
        self.assertEqual(sum(a.audit_disjoint(split()).values()), 820)
        cases = []
        for key in ("target", "fit"):
            s = split()
            s[key][0], s[key][1] = s[key][1], s[key][0]
            cases.append(s)
        alias = split()
        alias["waves"][0]["assess"][2] = alias["fifth"]["learn"][0][1]
        cases.append(alias)
        swap = split()
        swap["support"][0].append(swap["support"][1].pop(0))
        cases.append(swap)
        for group in cases:
            with self.assertRaises(ValueError):
                a.audit_disjoint(group)

    def test_interruption(self):
        e, labels, lines = recorded()
        result = a.check_pause(e, labels, lines, "mark")
        self.assertEqual(result["distinct_requests"], 202)
        for field, value in (
            ("lock", "other"),
            ("min", 0),
            ("free_at_resume", 12),
            ("repeated_requests", 2),
            ("last_part", 420),
            ("next_part", 424),
            ("at_utc", "2026-12-29T15:29:00Z"),
            ("ledger", "wrong"),
            ("observed_utc", "2026-12-29T15:22:00Z"),
        ):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    a.check_pause({**e, field: value}, labels, lines, "mark")
        for i in (1, 500, 502):
            changed = lines.copy()
            changed[i] = pack(dict(json.loads(changed[i]), item="fake"))
            with self.assertRaises(ValueError):
                a.check_pause(e, labels, changed, "mark")
        with self.assertRaises(ValueError):
            a.check_pause(e, labels, lines[:-1], "mark")

    def test_article_accounting(self):
        record = dict(
            records=4950000,
            flow={"projected": 20001, "other": 4929999},
            eligible_before_overlap=[10501, 9500],
        )
        roster = dict(
            flow=dict(
                frame=dict(
                    records=4950000, projected=20001, ambiguous_aliases=1, unambiguous=20000
                ),
                ordered=dict(admitted=19900, earlier_inventory=100),
                population=dict(counts=[11000, 8900]),
            ),
            allocation=dict(
                candidates=[800, 600], shared=400, disposition=dict(selected=820, unused=180)
            ),
            selected=dict(
                counts=[500, 320],
                ready=True,
                boundaries=dict(tied=525, separated=295),
                selected_articles=19680,
                groups=split(),
                signatures=32000,
                historical_journals=[{"mock": 50}, {"mock": 275}],
            ),
        )
        x = a.accounting(record, roster)
        self.assertEqual(x["boundary_target_bounds"]["tied"], [1, 296])
        self.assertEqual(x["admitted_not_selected"], 220)
        self.assertEqual(x["prior_target_bounds"]["mock"], [251, 275])
        for key in ("admitted", "other"):
            update = deepcopy(roster)
            update["flow"]["ordered"][key] = 19899
            with self.assertRaises(ValueError):
                a.accounting(record, update)
