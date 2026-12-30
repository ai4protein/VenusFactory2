"""Synthetic tests of grouping, carry-over of exclusions and round ordering."""

from datetime import date, timedelta
import unittest

from open_data import location, subset
from pairs import Candidate, Pairs, Roster, WIDTH, schedule, select_pair


def sample(i, day=None, authors=None, targets=None, serials=None):
    return Candidate(
        i,
        date(2020, 1, 1) + timedelta(days=i if day is None else day),
        frozenset(authors or [i]),
        frozenset(serials or [str(i)]),
        None,
        tuple((j, frozenset([v])) for j, v in enumerate(targets or range(i * 10, i * 10 + 8))),
    )


def fake_rows(count=100):
    return [
        dict(
            cluster=str(j),
            c="PMC" + str(j * 1000 + i + 10000),
            i=str(j * 1000 + i + 1),
            date=str(2018 + 4 * (i % 2)) + "-01-" + str(i + 1).zfill(2),
        )
        for j in range(count)
        for i in range(20)
    ]


class Sampling(unittest.TestCase):
    def test_lock_order_and_reserved(self):
        pool = fake_rows()
        a = schedule(pool)
        self.assertEqual(a.public(), schedule(pool[::-1]).public())
        self.assertEqual(len(a.groups), 36)
        self.assertEqual(len(a.records), 360)
        prior = subset(pool)
        self.assertEqual(len(prior), 32)
        self.assertTrue(all(row["cluster"] in a.held for row in prior.values()))
        self.assertTrue(all(row["cluster"] not in a.held for row in a.records.values()))
        self.assertTrue(all(len(slots) == 10 for p, slots in a.groups.values()))
        self.assertEqual(len({r["cluster"] for r in a.records.values()}), 36)

    def test_ambiguous_dates_and_alias_exclusions(self):
        left = sample(1)
        for expected, right, forbidden in [
            ("author", sample(2, authors=[1]), set()),
            ("date", sample(2, day=1), set()),
            ("target", sample(2, targets=range(17, 25)), set()),
            ("target", sample(2), {11}),
        ]:
            self.assertEqual(select_pair(left, right, forbidden), (expected, None))
        right = sample(2, targets=range(17, 26))
        name, (papers, markers) = select_pair(right, left, set())
        self.assertEqual(name, "selected")
        self.assertEqual(len(markers), 16)
        self.assertEqual(papers[1][1], list(range(1, 9)))
        self.assertEqual(papers[0][0], left)

    def test_round_revalidation_and_outcome_independence(self):
        rows = {k: dict(i=str(k + 1), c="PMC" + str(k + 1), date="2020-01-01") for k in range(8)}
        groups = {0: (0, (0, 1)), 1: (0, (2, 3, 4, 5)), 2: (1, (6, 7))}
        evidence = [
            sample(0),
            sample(1),
            sample(2, authors=[1]),
            sample(3, serials=["0"]),
            sample(4),
            sample(5),
            sample(6, targets=range(11, 19)),
            sample(7),
        ]
        r = Roster(rows, groups, frozenset())
        x = Pairs(r, list(rows.values()), lambda i, _, e: evidence[i])
        with self.assertRaises(ValueError):
            x.advance(0, 0, [dict(slot=2), dict(slot=0)])
        for phase in (0, 1):
            for k in range(WIDTH):
                x.advance(phase, k, [dict(slot=i) for i in x.wave(phase, k)])
        self.assertEqual(set(x.accepted), {0, 1})
        self.assertEqual(x.accepted[1]["papers"][0][0], 4)
        self.assertEqual(x.stats[0]["articles"]["prior_serial"], 1)
        self.assertEqual(x.stats[0]["pairs"]["new_author"], 2)
        self.assertEqual(x.stats[1]["pairs"]["target"], 1)
        self.assertEqual(x.result(0)["used_by_year"], {"2020": 4})

    def test_unsigned_version_path(self):
        self.assertTrue(location("PMC12345").endswith("/PMC12345.1/PMC12345.1.xml"))
        for text in ("PMC1/..", "pmc123", "123", "PMC4.1", "PMC1?key", "/etc"):
            with self.assertRaises(ValueError):
                location(text)


if __name__ == "__main__":
    unittest.main()
