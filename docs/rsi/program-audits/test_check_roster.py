"""Synthetic-only checks of publication eligibility, partitioning and order."""

from hashlib import sha256
import unittest

from check_roster import check


def _hex(n):
    return format(n, "064x")


def _row(n, journal=6, published="2026-04-01", **changes):
    return dict(i=_hex(n), t=_hex(n + 1000), d="", j=_hex(journal),
                p=published, x="2026-01-01") | changes


def _sorted(role, numbers):
    def priority(k):
        return sha256(f"program-{role}-01/{k}".encode()).hexdigest()

    return sorted(map(_hex, numbers), key=priority)


class RosterTest(unittest.TestCase):
    def test_assignment_dates_and_exact_order(self):
        rows = [_row(1, 5, "2026-02-01"), _row(2, 10, "2026-03-31"),
                _row(3, 5, "2026-03-05"), _row(4), _row(5), _row(6),
                _row(7, 6, "2026-07-31", x="2026-11-30"),
                _row(8, 7, "2026-04-08", d=_hex(30)),
                _row(9, 8), _row(10, 9), _row(11, 5), _row(12, 6, "2026-03-31")]
        fit = _sorted("fit", [1, 2, 3])
        first = _sorted("paper", [4, 5, 6])
        dev = {_hex(6): first + [_hex(7)], _hex(7): [_hex(8)]}
        self.assertIsNone(check(rows[::-1], fit, dev))
        for bad in [fit[::-1], fit[1:], fit + fit[:1], fit + [_hex(4)]]:
            with self.assertRaises(ValueError):
                check(rows, bad, dev)
        for bad in [first, first[::-1] + [_hex(7)], [_hex(7)] + first,
                    first + [_hex(7)] * 2, first + [_hex(8)], first + [fit[0]]]:
            with self.assertRaises(ValueError):
                check(rows, fit, dev | {_hex(6): bad})
        for bad in [{}, dev | {_hex(5): []}, dev | {_hex(1): [_hex(4)]}]:
            with self.assertRaises(ValueError):
                check(rows, fit, bad)

    def test_duplicate_scope_and_cross_role_collisions(self):
        source = _row(1, 5, "2026-03-01", d=_hex(100))
        for field in ("i", "t", "d"):
            for change in ({}, {"p": "2025-12-01"}, {"j": ""}, {"x": ""}):
                other = _row(2) | {field: source[field]} | change
                with self.subTest(field=field, change=change):
                    check([source, other], [], {})
                    with self.assertRaises(ValueError):
                        check([other, source], [source["i"]], {})
        # All three rows participate in a duplicate even though the middle
        # one is already excluded. Equal keys across different fields are OK.
        rows = [_row(1), _row(2, t=_hex(1001), d=_hex(90)),
                _row(3, d=_hex(90)), _row(4, t=_hex(1)), _row(5, 7)]
        check(rows, [], {_hex(6): [_hex(4)], _hex(7): [_hex(5)]})

    def test_missing_and_out_of_range(self):
        rows = [_row(n + 1, **{k: ""}) for n, k in enumerate(("p", "x", "j", "t"))]
        rows += [_row(6, 5, "2026-01-31"), _row(7, 6, "2026-08-01"),
                 _row(8, x="2025-12-31"), _row(9, x="2026-12-01")]
        check(rows, [], {})
        check([], [], {})
        with self.assertRaises(ValueError):
            check(rows, [], {_hex(6): [_hex(8)]})

    def test_bad_projection_rejected_even_when_unused(self):
        bad = [dict(i=""), dict(j=None), dict(t="a" * 63), dict(d="g" * 64),
               dict(i="A" * 64), dict(p="2026-02-29"), dict(x="2026-11-31"),
               dict(p="20260201"), dict(x="2026-W20-1"), dict(p=None),
               dict(x=20261002), dict(extra=1)]
        for change in bad:
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError):
                check([_row(9, 8) | change], [], {})
        with self.assertRaises(ValueError):
            check([{}], [], {})


if __name__ == "__main__":
    unittest.main()
