"""No external files or outcomes are used in the fabricated assignment tests."""
import unittest
import assignment as x


def rows(n, group="g", at=2003, offset=0, duplicate=False):
    return [
        x.A.eligible.Article(i + offset, str(i + offset), at + i % 3,
                             ("n" + str(offset if duplicate else i + offset),), group)
        for i in range(n)
    ]


class TestRoster(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual([x.role(i) for i in (0, 19, 20, 403, 404, 499, 500, 660)],
                         ["fit"] * 2 + ["authoring"] * 2 + ["reserved"] * 2 + ["prior_late"] * 2)
        for i in [True, -1, 661, 20.5]:
            with self.assertRaises(Exception):
                x.role(i)

    def test_exclusions(self):
        counts, out = x.late_only({(1, "g"): rows(6), (0, "e"): rows(3, "e", 1996)},
                                  {0, 2}, {"n0", "n3", "n4"})
        self.assertEqual(dict(counts), {"assigned": 2, "linked_author": 2, "remaining": 2})
        self.assertEqual([v.slot for v in out["g"]], [1, 5])

    def test_no_reservation_on_failure(self):
        data = {"u": rows(24, "u", duplicate=True), "g": rows(24), "w": rows(23, "w")}
        book, authors, report = x.choose(data, {"g": 0}, False)
        self.assertEqual(set(book), {"g"})
        self.assertEqual(len(authors), 24)
        self.assertEqual(report["candidates"], 2)
        self.assertEqual(x.choose(data, {"g": 0}, True)[0], {})

    def test_no_duplicate_person(self):
        rows_a = rows(24, "a")
        rows_b = rows(24, "b", offset=23)
        book = x.choose({"a": rows_a, "b": rows_b}, {}, False)[0]
        self.assertEqual(len(book), 1)

    def test_priority(self):
        roster = {"a": 500, "b": 404, "c": 1, "d": 403, "e": 500}
        self.assertEqual(set(x.ordering(roster, roster, 2)[:2]), {"c", "d"})
        self.assertEqual(x.ordering(roster, roster, 2),
                         x.ordering(dict(reversed(list(roster.items()))), roster, 2))

    def test_missing_role(self):
        with self.assertRaises(Exception):
            x.ordering({"a": 1, "b": 2}, {"a": 10}, 1)


if __name__ == "__main__":
    unittest.main()
