"""Independent rate audit against synthetic calendars and hand calculations."""
from copy import deepcopy
from datetime import date, timedelta
from fractions import Fraction as Q
from hashlib import sha256
import json
import unittest

from audit_rates import verify, _correlation, _forecast, _ppm
import lag_panel  # Only to generate synthetic banks for the independent verifier.


def journals(panel):
    result = []
    for i in range(500):
        name = f"v{i}"
        if int(sha256(("lag-panel-v1/"+name).encode()).hexdigest(), 16) % 2 == panel:
            result.append(name)
        if len(result) == 3:
            return result
    raise AssertionError("Synthetic venue allocation failed")


def sample():
    rows = []

    def add(day, venue, delay):
        published = date(2022, 1, 1)+timedelta(days=day-1)
        rows.append(dict(number=str(101+len(rows)), date=published.isoformat(), venue=venue,
                         indexed=(published+timedelta(days=delay)).isoformat()))

    for p in range(2):
        a, b, c = journals(p)
        for i in range(12):
            add(1 if i < 6 else 37, a if i < 6 else b, 8 if i < 6 else 7)
        for t in range(20):
            day = 46+16*t
            add(day, a, (7, 8, -3, 0)[t % 4])
            add(day+7, b, (90, 91, 0, 1)[t % 4])
            if t % 3 == 0:
                add(day+2, c, 14+p if t % 2 else 0)
        for day in (38, 45, 54, 61, 358, 365):
            add(day, a, 8)
    return rows[::-1]


def build(rows):
    panels, info = lag_panel.allocate(rows, {"synthetic": True})
    bank = lag_panel.build(rows, panels, info)
    return panels, info, json.loads(json.dumps(bank))


class RateAuditTests(unittest.TestCase):
    def test_end_to_end_and_intervals(self):
        rows = sample()
        panels, info, bank = build(rows)
        result = verify(rows, panels, bank, info=info)
        self.assertEqual(result, dict(panels=2, windows=40, initial=24, predicted=94,
                                      waiting=12, allocation_checked=True))
        self.assertFalse(verify(rows[::-1], panels, bank)["allocation_checked"])
        self.assertEqual(bank["included_dates"], dict(before=10, same=28, one_to_seven=32,
                                                    eight_to_ninety=38, later=10))

    def test_exact_rounding_and_combined_shrinkage(self):
        self.assertEqual([_ppm(Q(i, 2_000_000)) for i in (1, 3, 5, 7, 1_999_999)],
                         [0, 2, 2, 4, 1_000_000])
        hist = [[("a", 0, 1), ("a", 0, 1), ("b", 1, 0), ("b", 1, 0)],
                [("a", 0, 1), ("b", 1, 0)]]
        a, new = _forecast(hist, [8, 1, 3, 2, 1], [("a", 0), ("new", 0)])
        self.assertEqual(a, (500000, 714286, 636364, 500000, 792208, 714286, 1000000))
        self.assertEqual(new, (500000, 500000, 636364, 500000, 636364, 500000, 500000))
        # The first selector sees a zero-loss tie. Old observations only affect
        # q and cumulative features, not the last two batch counts.
        hist.insert(0, [("a", 0, 0)]*3)
        out = _forecast(hist, [0]*5, [("b", 2)])[0]
        self.assertEqual(out[0], 350000)
        self.assertEqual(out[5], out[0])
        self.assertEqual(out[3], 440000)

    def test_ordered_pairs_against_explicit_enumeration(self):
        for data in ({"a": [1], "b": [0]}, {"a": [1, 0]}, {"a": [1, 1], "b": [0, 0]},
                     {"a": [0, 0, 0], "b": [1, 1, 0, 1], "c": [0, 1]}):
            for q in (Q(1, 4), Q(1, 2), Q(5, 9)):
                terms = [(y-q)*(z-q) for group in data.values()
                         for i, y in enumerate(group) for j, z in enumerate(group) if i != j]
                raw = sum(terms)/(len(terms)*q*(1-q)) if terms else Q()
                self.assertEqual(_correlation(data, q), max(0, min(1, raw)))

    def test_waiting_labels_only_change_all_dates(self):
        rows = sample()
        panels, info, reference = build(rows)
        active = {number for panel in panels for window in panel for number in window}
        for row in rows:
            if row["number"] not in active:
                row["indexed"] = row["date"]
        changed = lag_panel.build(rows, panels, info)
        self.assertNotEqual(reference["all_dates"], changed["all_dates"])
        self.assertEqual(reference["included_dates"], changed["included_dates"])
        self.assertEqual(reference["panels"], changed["panels"])
        verify(rows, panels, changed, info=info)
        with self.assertRaises(ValueError):
            verify(rows, panels, reference, info=info)

    def test_current_labels_cannot_change_current_forecasts(self):
        rows = sample()
        panels, info, original = build(rows)
        for row in rows:
            if row["number"] in panels[0][10]:
                day = date.fromisoformat(row["date"])
                row["indexed"] = (day+timedelta(days=8)).isoformat() if (
                    date.fromisoformat(row["indexed"])-day).days <= 7 else day.isoformat()
        new = lag_panel.build(rows, panels, info)
        verify(rows, panels, new, info=info)
        a, b = (bank["panels"][0]["windows"] for bank in (original, new))
        self.assertEqual(a[:9], b[:9])
        self.assertEqual(a[9]["distances"], b[9]["distances"])
        self.assertNotEqual(a[9]["errors"], b[9]["errors"])
        self.assertNotEqual(a[10:], b[10:])
        self.assertEqual(original["panels"][1], new["panels"][1])

    def test_calendar_rejected_before_outcome_access(self):
        class Blind(dict):
            def __getitem__(self, key):
                if key == "indexed":
                    raise AssertionError("Consulted a label before freezing membership")
                return super().__getitem__(key)

        rows = [Blind(row) for row in sample()]
        panels, info = lag_panel.allocate(rows, {"synthetic": True})
        swapped = (panels[0][:1]+(panels[0][2], panels[0][1])+panels[0][3:], panels[1])
        merged = (tuple(tuple(sorted(a+b, key=int)) for a, b in zip(*panels)),)
        for changed in (panels[::-1], swapped, merged, (), panels[:1]):
            with self.assertRaises(ValueError):
                verify(rows, changed, {}, info=info)
        with self.assertRaises(ValueError):
            verify(rows+rows[:1], panels, {}, info=info)
        with self.assertRaises(ValueError):
            verify([], (), {})

    def test_mutated_aggregates_and_commitment(self):
        rows = sample()
        panels, info, bank = build(rows)
        for kind, length in (("errors", 7), ("distances", 10)):
            for i in range(length):
                altered = deepcopy(bank)
                altered["panels"][0]["windows"][0][kind][i] += 1
                with self.subTest(kind=kind, i=i), self.assertRaises(ValueError):
                    verify(rows, panels, altered, info=info)
        with self.assertRaises(ValueError):
            verify(rows, panels, bank, info=dict(info, plan="changed"))
        with self.assertRaises(ValueError):
            verify(rows, panels, dict(bank, private_rows=[]))
        bad = deepcopy(bank)
        bad["panels"][0]["observed"][1][1] = True
        with self.assertRaises(ValueError):
            verify(rows, panels, bad)


if __name__ == "__main__":
    unittest.main()
