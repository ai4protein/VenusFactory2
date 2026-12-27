"""Synthetic checks for the global outlet allocation and role assignment."""
from collections import defaultdict
from unittest import TestCase
from unittest.mock import patch

from allocation import allocate, intake


YEARS = tuple(range(2001, 2008))
PILOT = (1998, 1999)


def outlet(number):
    return f"serial{number}", f"journal{number}"


def label_row(number):
    return [(number // (4 ** k)) % 4 for k in range(4)]


def add(pool, number, year, *, first=0, last=12, shared=(), journal=None):
    """Encode an outlet number as four counts for checking the returned positions."""
    journal = journal or outlet(number)
    for i in range(first, last):
        text = f"{year}{number:05}{i:02}"
        pair = shared[i] if i < len(shared) else text
        row = (f"{year}-01-{i+1:02}", text, ("alpha"+pair, "bravo"+pair),
               int(i % 3 < label_row(number)[i // 3]))
        pool[journal].append(row)


def run(pool):
    return allocate(dict(pool), YEARS, PILOT)


class Allocation(TestCase):
    def test_capacity_and_independent_role_order(self):
        pool = defaultdict(list)
        for n in range(181):
            add(pool, n, PILOT[0], last=6)
            add(pool, n, PILOT[1], first=6)
        for i, y in enumerate(YEARS):
            for n in range(133 if i == 6 else 37):
                add(pool, 256 * (i + 1) + n, y)
        pilot, stages, audit = run(pool)
        self.assertEqual(len(pilot), 180)
        self.assertEqual([b["year"] for b in stages], list(YEARS))
        for i, p in enumerate(["pilot"] + list(map(str, YEARS))):
            size = 180 if i == 0 else 132 if i == 7 else 36
            kept = sorted(range(size+1), key=lambda n:
                          intake.tag("archive-pick-v1", p, *outlet(256*i+n)))[:size]
            ordered = sorted(kept, key=lambda n: intake.tag("archive-role-v1", p, *outlet(256*i+n)))
            expected = [label_row(n) for n in ordered]
            if i == 0:
                self.assertEqual(pilot, expected)
                report = audit["pilot"]
            else:
                stage = stages[i-1]
                self.assertEqual(stage["calibration"], expected[:12])
                self.assertEqual(stage["rows"], expected[12:])
                self.assertEqual(stage["groups"], list(range(size-12)))
                report = audit["stages"][i-1]
            self.assertEqual(report, dict(year="pilot" if not i else int(p), target=size,
                             candidates=size+1, selected=size, blocked=0, available=1,
                             shortfall=0, support=12 if i else 0, score=size-12 if i else size))

    def test_test_priority_and_global_identity_conflicts(self):
        pool = defaultdict(list)
        add(pool, 1, YEARS[-1], shared=("global",))
        add(pool, 1, PILOT[0])
        add(pool, 2, YEARS[0], journal=(outlet(1)[0], "alias"))
        add(pool, 3, YEARS[1], journal=("alternate", outlet(1)[1]))
        add(pool, 4, YEARS[2], shared=("global",))
        pilot, stages, audit = run(pool)
        self.assertFalse(pilot)
        self.assertEqual(stages[-1]["calibration"], [label_row(1)])
        self.assertEqual([p["selected"] for p in audit["stages"]], [0]*6 + [1])
        self.assertEqual([p["blocked"] for p in audit["stages"]], [1]*3 + [0]*4)
        self.assertEqual(audit["pilot"]["blocked"], 1)
        self.assertEqual(audit["stages"][-1]["shortfall"], 131)

    def test_availability_precedes_competition(self):
        pool = defaultdict(list)
        # The flexible outlet competes only with 1. Outlet 1 competes with both
        # 2 and 3, but its single available period takes precedence.
        add(pool, 1, YEARS[-1], shared=("left", "right"))
        add(pool, 2, YEARS[-1], shared=("left",))
        add(pool, 2, YEARS[1])
        add(pool, 3, YEARS[0], shared=("right",))
        _, stages, _ = run(pool)
        self.assertEqual(stages[-1]["calibration"], [label_row(1)])
        self.assertEqual(stages[1]["calibration"], [label_row(2)])
        self.assertFalse(stages[0]["calibration"])

    def test_distinct_competitors_and_score_conflicts(self):
        pool = defaultdict(list)
        for n in range(1, 14):
            add(pool, n, YEARS[0])
        # A star. Several pairs shared by the same two outlets count once.
        add(pool, 14, YEARS[0], shared=("u", "v", "w"))
        add(pool, 15, YEARS[0], shared=("u", "v", "w", "x"))
        add(pool, 16, YEARS[0], shared=("x",))
        _, stages, audit = run(pool)
        rows = stages[0]["calibration"] + stages[0]["rows"]
        self.assertCountEqual(rows, [label_row(n) for n in (*range(1, 15), 16)])
        self.assertEqual(stages[0]["groups"], [0, 1, 2])
        self.assertEqual(audit["stages"][0]["blocked"], 1)

    def test_recompute_pressure_and_break_period_ties(self):
        pool = defaultdict(list)
        for n in (1, 2, 3):
            for y in YEARS[:2]:
                add(pool, n, y)
        add(pool, 4, PILOT[0])
        add(pool, 4, YEARS[3])
        pilot, stages, _ = run(pool)
        self.assertEqual(pilot, [label_row(4)])
        self.assertFalse(stages[3]["calibration"])
        first = min(range(2), key=lambda i: intake.tag("archive-period-v1", str(YEARS[i])))
        self.assertEqual(len(stages[first]["calibration"]), 2)
        self.assertEqual(len(stages[1-first]["calibration"]), 1)
        self.assertCountEqual(stages[0]["calibration"] + stages[1]["calibration"],
                              [label_row(n) for n in (1, 2, 3)])

    def test_mask_all_candidates_before_extracting_selected_labels(self):
        pool = defaultdict(list)
        for n in range(38):
            add(pool, n, YEARS[0])
        original = intake.extract
        calls = []

        def observe(rows):
            calls.append((rows[0][1], tuple(r[-1] for r in rows)))
            return original(rows)

        with patch.object(intake, "extract", side_effect=observe):
            _, stages, audit = run(pool)
        self.assertEqual(len(calls), 38+36)
        self.assertTrue(all(not any(flags) for _, flags in calls[:38]))
        inverted = {j: [(*r[:3], 1-r[3]) for r in reversed(records)]
                    for j, records in reversed(list(pool.items()))}
        _, changed, again = run(inverted)
        self.assertEqual(audit, again)
        for field in ("calibration", "rows"):
            self.assertEqual(changed[0][field], [[3-n for n in row] for row in stages[0][field]])

    def test_masks_keep_date_and_signature_filters(self):
        pool = defaultdict(list)
        add(pool, 1, YEARS[0], shared=("same", "same"))
        add(pool, 2, YEARS[0])
        records = pool[outlet(2)]
        records[-1] = (records[0][0], *records[-1][1:])
        add(pool, 3, YEARS[0], last=6)
        add(pool, 3, YEARS[1], first=6)
        add(pool, 4, 2000)
        pilot, stages, audit = run(pool)
        self.assertFalse(pilot)
        self.assertTrue(all(not p["calibration"] and not p["rows"] for p in stages))
        self.assertTrue(all(p["candidates"] == 0 for p in audit["stages"]))

    def test_invalid_calendar(self):
        for years, pilot in ((YEARS[1:], PILOT), (YEARS[::-1], PILOT),
                             (YEARS, (YEARS[0],)), (YEARS, ()), (YEARS, PILOT*2)):
            with self.assertRaises(ValueError):
                allocate({}, years, pilot)
