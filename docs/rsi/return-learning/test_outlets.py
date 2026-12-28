"""Synthetic tests of outlet assignment before projection of paired labels."""
from copy import deepcopy
from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch

import outlets


def digest(purpose, *fields):
    return sha256(("window-" + purpose + "-v1|" + "|".join(fields)).encode()).hexdigest()


def journal(n):
    return f"serial{n}", f"journal{n}"


def paper(n, day, *, bits=(0, 0), people=None, suffix=""):
    code = f"{n:03}{day:02}{suffix}"
    return (f"2001-01-{day:02}", code, people or ("first"+code, "second"+code), bits)


def records(n, size=12, bits=(0, 0)):
    return [paper(n, i, bits=bits) for i in range(1, size+1)]


class Outlets(TestCase):
    def check_counts(self, report):
        self.assertTrue(all(type(v) is int and v >= 0 for v in report.values()))
        self.assertEqual(report["outlets"], report["selected"] + report["excluded"])
        self.assertEqual(report["excluded"], report["insufficient_dates"] +
                         report["insufficient_after_conflicts"])
        self.assertEqual(report["outlets"], report["candidates"] + report["insufficient_dates"])
        self.assertEqual(report["used"], 12 * report["selected"])
        self.assertEqual(report["conflicts"], report["across_conflicts"] + report["within_conflicts"])
        self.assertEqual(report["screened"], report["used"] + report["discarded"] +
                         report["same_day"] + report["conflicts"])

    def test_chronology_and_independent_role_order(self):
        pool = {}
        expected = {}
        for n in range(8):
            rows = [paper(n, d, bits=(int((d-1)//3 == n % 4), int(d <= n+1)))
                    for d in range(1, 14)]
            pool[journal(n)] = rows[::-1]
            expected[journal(n)] = [[3*int(j == n % 4) for j in range(4)],
                                    [min(3, max(0, n+1-3*j)) for j in range(4)]]
        original = deepcopy(pool)
        rows, report = outlets.select(pool)
        order = sorted(pool, key=lambda key: digest("role", *key))
        self.assertEqual(rows, [expected[k] for k in order])
        self.assertEqual(original, pool)
        self.assertEqual(report["screened"], 96)
        self.assertEqual(report["articles"], 104)
        self.check_counts(report)

        inverse = {k: [(*r[:3], (1-r[3][0], 1-r[3][1])) for r in reversed(pool[k])]
                   for k in reversed(pool)}
        changed, again = outlets.select(inverse)
        self.assertEqual(report, again)
        self.assertEqual(changed, [[[3-v for v in endpoint] for endpoint in row] for row in rows])

    def test_fewest_dates_first_even_with_more_articles_and_later_hash(self):
        first, second = sorted((journal(1), journal(2)), key=lambda k: digest("select", *k))
        scarce = records(1, bits=(1, 0))
        scarce.extend(paper(1, 3, suffix=s, bits=(1, 0)) for s in ("2", "3"))
        plentiful = records(2, 13, bits=(0, 1))
        for i in range(2):
            plentiful[i] = paper(2, i+1, people=scarce[i][2][::-1], bits=(0, 1))
        rows, report = outlets.select({first: plentiful, second: scarce, journal(3): records(3, 11)})
        self.assertEqual(rows, [[[3]*4, [0]*4]])
        self.assertEqual(report["candidates"], 2)
        self.assertEqual(report["across_conflicts"], 2)
        self.assertEqual(report["discarded"], 11)
        self.assertEqual(report["same_day"], 2)
        self.check_counts(report)

    def test_select_hash_tie_break_and_partial_signature_overlap(self):
        pool = {journal(n): records(n, bits=(n % 2, 1-n % 2)) for n in (1, 2)}
        pool[journal(1)][0] = paper(1, 1, people=("alice", "bob", "carol"), bits=(1, 0))
        pool[journal(2)][0] = paper(2, 1, people=("dave", "carol", "alice"), bits=(0, 1))
        n = min((1, 2), key=lambda x: digest("select", *journal(x)))
        rows, report = outlets.select(pool)
        self.assertEqual(rows, [[[3*(n % 2)]*4, [3*(1-n % 2)]*4]])
        self.assertEqual(report["across_conflicts"], 1)
        self.check_counts(report)

    def test_same_day_fallback_and_first_nonconflicting_hash(self):
        a, b = records(1), records(2, 13)
        choices = sorted((paper(2, 1, suffix=s) for s in ("2", "3", "4")),
                         key=lambda r: digest("day", r[1]))
        choices[0] = (*choices[0][:2], a[0][2][::-1], object())
        # Sharing one name is allowed. Sharing two is disqualifying.
        choices[1] = (*choices[1][:2], (a[0][2][0], "other"), (1, 1))
        choices[2] = (*choices[2][:3], object())
        b[:1] = choices[::-1]
        b[-1] = (*b[-1][:3], object())
        rows, report = outlets.select({journal(1): a, journal(2): b})
        self.assertCountEqual(rows, [[[0]*4, [0]*4], [[1, 0, 0, 0], [1, 0, 0, 0]]])
        self.assertEqual(report["across_conflicts"], 1)
        self.assertEqual(report["same_day"], 1)
        self.check_counts(report)

    def test_failed_journal_releases_every_pair(self):
        failed = records(1, bits=object())
        failed[-1] = paper(1, 12, people=failed[0][2][::-1], bits=object())
        later = records(2, 13)
        later[0] = paper(2, 1, people=failed[0][2], bits=(1, 0))
        later[1] = paper(2, 2, people=failed[8][2], bits=(0, 1))
        rows, report = outlets.select({journal(2): later, journal(1): failed})
        self.assertEqual(rows, [[[1, 0, 0, 0], [1, 0, 0, 0]]])
        self.assertEqual(report["within_conflicts"], 1)
        self.assertEqual(report["across_conflicts"], 0)
        self.assertEqual(report["discarded"], 11)
        self.check_counts(report)

    def test_labels_are_read_only_after_all_role_hashes(self):
        roles, reads = [], []
        original = outlets._tag

        def trace(label, *parts):
            if label == "window-role-v1":
                roles.append(parts)
            return original(label, *parts)

        class Record(list):
            def __getitem__(self, key):
                if key in (3, -1):
                    reads.append(len(roles))
                return super().__getitem__(key)

            def __iter__(self):
                raise AssertionError("Do not unpack labels while selecting")

        pool = {journal(n): list(map(Record, records(n, 13))) for n in range(4)}
        with patch.object(outlets, "_tag", side_effect=trace):
            _, report = outlets.select(pool)
        self.assertEqual(reads, [4]*48)
        self.assertEqual(report["selected"], 4)
        self.check_counts(report)

    def test_invalid_metadata_and_selected_labels(self):
        bad = [("bad", "1", ("a", "b"), (0, 0)),
               ("2001-02-29", "1", ("a", "b"), (0, 0)),
               ("2001-01-01", "1", ("a", "a"), (0, 0)),
               ("2001-01-01", "1", ("a",), (0, 0)),
               ("2001-01-01", "1", ("a", "b"), (0,)),
               ("2001-01-01", "1", ("a", "b"), (0, 2)),
               ("2001-01-01", "1", ("a", "b"), (True, 0))]
        for row in bad:
            with self.assertRaises(ValueError):
                outlets.select({journal(1): [row] + records(1)[1:]})
        for pool in (None, {journal(1): records(1), journal(2): records(1)},
                     {journal(1): [], ("serial1", "new"): []},
                     {journal(1): [], ("other", "journal1"): []}):
            with self.assertRaises(ValueError):
                outlets.select(pool)
        rows, report = outlets.select({})
        self.assertEqual(rows, [])
        self.check_counts(report)
