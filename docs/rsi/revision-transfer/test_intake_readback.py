"""Check page recovery and allocation identities using invented counts only."""
from copy import deepcopy
from unittest import TestCase

from source import SUBJECTS, periods
import intake_readback as check


def allocation():
    field = dict(months={"2024-01": 7, "2024-02": 2}, targets=9,
                 groups=3, sizes={"2": 1, "3": 1, "4": 1}, observations=11, unfilled=1)
    return dict(fit=60, bank=30, teaching=[41]*4,
                evaluation={s: deepcopy(field) for s in SUBJECTS},
                failures=["small sample"], sufficient=False,
                used=60+30+4*41+2*(9+11), unused=40)


class Intake(TestCase):
    def test_recovery_reconciles_by_quarter(self):
        groups = [dict(span=list(v), pages=2, attempts=2+(i == 7), versions=175)
                  for i, v in enumerate(periods())]
        failure = dict(file="part-07-0090-try01.json", status="status", http=503,
                       started="2020-01-01T00:02:00+00:00", ended="2020-01-01T00:02:01+00:00")
        timing = dict(first="2020-01-01T00:00:00+00:00", last="2020-01-01T00:10:00+00:00",
                      minimum_us=2_000_000, count=89, statuses={"ok": 88, "status": 1}, incomplete=[failure])
        record = dict(groups=groups, timing=timing, versions=175*44)
        self.assertEqual(check.verify_pages(record)["pages"], 88)
        for row, key, new in ((groups[0], "span", groups[1]["span"]), (timing, "minimum_us", 1_900_000),
                              (timing, "last", "2020-01-01T00:02:11+00:00"), (timing, "count", 88),
                              (timing, "incomplete", []), (failure, "file", "part-08-0090-try01.json"),
                              (failure, "file", "part-07-0210-try01.json")):
            old = row[key]
            row[key] = new
            self.assertRaises(ValueError, check.verify_pages, record)
            row[key] = old

    def test_overlapping_prior_and_ambiguous_exclusions(self):
        data = dict(works=410, components=396, direct=20, hits={**{str(i): 1 for i in range(22)}, "window": 1, "matched": 1},
                    unique_pairs=514, extra_rows=3, repeated_pairs=2, repeated_works=1,
                    repeat_component=2, excluded_for_repeat=1,
                    statuses={"candidate": 361, "off_topic": 49},
                    eligible=361, linked=20, ambiguous=8, both=2, retained=334)
        check.verify_linkage(data, allocation())
        for key, change in (("both", 0), ("direct", 25), ("works", 409), ("retained", 333), ("direct", True),
                            ("unique_pairs", 409), ("repeated_pairs", 4), ("repeated_works", 0),
                            ("extra_rows", 1), ("repeat_component", 0), ("excluded_for_repeat", 0),
                            ("hits", {str(k): 1 for k in range(24)})):
            self.assertRaises(ValueError, check.verify_linkage, {**data, key: change}, allocation())

    def test_partial_groups_and_observation_counts(self):
        parts = allocation()
        check.verify_totals(parts)
        field = parts["evaluation"][SUBJECTS[0]]
        for key, change in (("sizes", {"3": 3}), ("months", {"2022-06": 7, "2024-02": 2}),
                            ("groups", 2), ("observations", 12), ("unfilled", 2)):
            old = field[key]
            field[key] = change
            self.assertRaises(ValueError, check.verify_totals, parts)
            field[key] = old
        parts["used"] += 1
        self.assertRaises(ValueError, check.verify_totals, parts)
