"""Anonymous calendar fixtures. Any attempt to access undisclosed fields fails."""
from datetime import date, timedelta
from hashlib import sha256
import json
import unittest

from lag_calendar import allocate


class Guard:
    def __init__(self, number, journal, day):
        stamp = (date(2022, 1, 1)+timedelta(days=day-1)).isoformat()
        self.allowed = dict(number=str(number), venue=journal, date=stamp)

    def __getitem__(self, name):
        if name not in self.allowed:
            raise AssertionError("Only the three allocation fields may be read")
        return self.allowed[name]


def keys(k):
    # Find one independent anonymous fixture for each residue class.
    result = {}
    i = 0
    while len(result) < k:
        key = sha256(f"anonymous/{i}".encode()).hexdigest()
        value = sha256(b"lag-panel-v1/"+key.encode("ascii")).digest()
        result.setdefault(int.from_bytes(value, "big") % k, key)
        i += 1
    return result


def cohort(k):
    records = []
    for j, journal in keys(k).items():
        dates = [37]*12
        for day in range(46, 351, 16):
            dates.extend([day, day+7])
        records.extend(Guard(52*j+t, journal, day) for t, day in enumerate(dates, 1))
    return records


class Calendar(unittest.TestCase):
    def test_every_day_and_all_wait_boundaries(self):
        data = [Guard(d, "journal", d) for d in range(1, 366)]
        panels, info = allocate(reversed(data))
        self.assertEqual(len(panels), 1)
        panel, = panels
        self.assertEqual(len(panel), 21)
        self.assertEqual(panel[0], tuple(map(str, range(1, 38))))
        for i, batch in enumerate(panel[1:]):
            self.assertEqual(batch, tuple(str(n) for n in range(46+16*i, 54+16*i)))
            self.assertLess(int(panel[i][-1])+7, int(batch[0]))
        self.assertEqual(panel[-1][-1], "357")
        self.assertEqual(info["waiting_days"], 168)
        self.assertEqual(info["waiting_by_interval"], [8]*21)
        self.assertEqual(info["waiting"], 168)
        self.assertEqual(info["assigned"], 197)
        self.assertEqual(info["assigned"]+info["waiting"], len(data))
        self.assertEqual(info["batch_sizes"], [[37]+[8]*20])
        self.assertEqual((panels, info), allocate(data))

    def test_largest_feasible_count_and_intact_journals(self):
        for k in (16, 12, 8, 6, 4, 2, 1):
            with self.subTest(k=k):
                data = cohort(k)
                panels, info = allocate(data[1::2]+data[::2])
                self.assertEqual(len(panels), k)
                self.assertEqual(info["panels"], k)
                self.assertEqual(info["panel_journals"], [1]*k)
                self.assertEqual(info["batch_sizes"], [[12]+[2]*20]*k)
                self.assertEqual([r["k"] for r in info["attempts"]], [16, 12, 8, 6, 4, 2, 1])
                self.assertEqual(next(r["k"] for r in info["attempts"] if r["feasible"]), k)
                self.assertEqual(info["assigned"], 52*k)
                for j, group in enumerate(panels):
                    self.assertEqual([int(n) for b in group for n in b], list(range(52*j+1, 52*j+53)))
                raw = (json.dumps(panels, separators=(",", ":"))+"\n").encode()
                self.assertEqual(info["fingerprint"], sha256(raw).hexdigest())
                self.assertTrue(all(v not in json.dumps(info) for v in keys(k).values()))

    def test_smallest_window_and_initialization_are_binding(self):
        data = cohort(1)
        for sample in ([], data[1:], data[:-1], data[:-1]+[Guard(80, "wait-only", 358)]):
            panels, info = allocate(sample)
            self.assertEqual(panels, ())
            self.assertEqual(info["panels"], 0)
            self.assertEqual(info["assigned"], 0)
            self.assertFalse(any(r["feasible"] for r in info["attempts"]))
        smaller, info = allocate(cohort(2)[:-1])
        self.assertEqual(len(smaller), 1)
        self.assertEqual(info["attempts"][-2]["short_windows"], 1)
        self.assertEqual(info["attempts"][-2]["short_panels"], 1)

    def test_extra_fields_never_change_the_plan(self):
        rows = [g.allowed for g in cohort(2)]
        expected = allocate(rows)
        actual = allocate(dict(r, indexed=object(), year=2018, extra=object()) for r in rows)
        self.assertEqual(expected, actual)
        updated = allocate(rows+[Guard(910000001, "waiting", 45)])
        self.assertEqual(actual[0], updated[0])
        self.assertEqual(actual[1]["fingerprint"], updated[1]["fingerprint"])
        self.assertNotEqual(actual[1]["source"], updated[1]["source"])
        self.assertNotIn("910000001", json.dumps(updated[1]))

    def test_reject_noncanonical_or_duplicated_identity_even_if_waiting(self):
        for values in (dict(number="001"), dict(number=1), dict(number=""), dict(venue=""),
                       dict(date="2023-01-01"), dict(date="2022-02-29"), dict(date="20220101")):
            row = Guard(10, "j", 45).allowed
            with self.subTest(fields=values), self.assertRaises(ValueError):
                allocate([dict(row, **values)])
        with self.assertRaises(ValueError):
            allocate([Guard(1, "one", 37), Guard(1, "two", 38)])


if __name__ == "__main__":
    unittest.main()
