"""Fictional publication projections for the independent roster check."""

from hashlib import sha256
import unittest

from check_roster import check


def key(n):
    return f"{n:064x}"


def paper(n, outlet=1, **changes):
    return dict(i=key(n), t=key(n + 1000), d="", c="", j=key(outlet),
                p="2009-01-01", x="2010-12-31", ok=True) | changes


def ordered(role, *numbers):
    return sorted(map(key, numbers),
                  key=lambda k: sha256(f"adapt-{role}/{k}".encode()).hexdigest())


class CheckRosterTest(unittest.TestCase):
    def test_buckets_and_order_without_minimum_size(self):
        fit = ordered("fit", 1, 2, 3)
        rows = [paper(1, 8), paper(2, 16), paper(3, 8)]
        # Force the earliest publication to come last under the fit digest.
        for row in rows:
            row["p"] = "2009-01-01" if row["i"] == fit[-1] else "2009-12-31"
        rows += [paper(4, 9, p="2009-12-31", x="2009-01-01"),
                 paper(5, 9), paper(6, 9), paper(7, 9)]
        rows += [paper(n + 10, n) for n in range(2, 8)]
        same_day = ordered("time", 5, 6, 7)
        dev = {key(n): [key(n + 10)] for n in (2, 3, 4)}
        dev[key(9)] = same_day + [key(4)]
        self.assertIsNone(check(rows[::-1], fit, dev))
        for bad in (fit[::-1], fit[:-1], fit + fit[:1], fit + [key(4)]):
            with self.assertRaises(ValueError):
                check(rows, bad, dev)
        for bad in (same_day, same_day[::-1] + [key(4)], [key(4)] + same_day,
                    same_day + [fit[0]], same_day + [key(4)] * 2):
            with self.assertRaises(ValueError):
                check(rows, fit, dev | {key(9): bad})
        for bad in ({}, dev | {key(8): []}, dev | {key(5): [key(15)]}):
            with self.assertRaises(ValueError):
                check(rows, fit, bad)

    def test_all_copies_removed_before_any_filter(self):
        a = paper(1, 8, d=key(101), c=key(102))
        for field in "itdc":
            for changed in ({"ok": False}, {"p": "2008-12-31"}, {"j": ""}, {}):
                b = paper(2, 7) | {field: a[field]} | changed
                c = paper(3, 4) | {field: a[field]}
                with self.subTest(field=field, changed=changed):
                    check([b, c, a], [], {})
                    check([a, b], [], {})
                    with self.assertRaises(ValueError):
                        check([a, b], [a["i"]], {})
        # Overlapping duplicate chains and keys equal across different fields.
        rows = [a, paper(2, c=key(102), d=key(103)), paper(3, d=key(103)), paper(4, t=key(1))]
        check(rows, [], {key(1): [key(4)]})

    def test_missing_or_out_of_window(self):
        rows = [paper(n, **{field: ""}) for n, field in enumerate("tjpx")]
        rows += [paper(10, ok=False), paper(11, p="2008-12-31"), paper(12, p="2010-01-01"),
                 paper(13, x="2008-12-31"), paper(14, x="2011-01-01")]
        check(rows, [], {})
        check([], [], {})

    def test_invalid_fields_rejected_before_selection(self):
        for bad in ({"i": ""}, {"t": "a" * 63}, {"c": "B" * 64}, {"j": "z" * 64},
                    {"d": None}, {"p": "2009-02-29"}, {"p": "20090131"},
                    {"x": "2010-W01-1"}, {"x": None}, {"ok": 1}, {"extra": False}):
            with self.subTest(field=next(iter(bad))), self.assertRaises(ValueError):
                check([paper(1, 6) | bad], [], {})
        with self.assertRaises(ValueError):
            check([{}], [], {})


if __name__ == "__main__":
    unittest.main()
