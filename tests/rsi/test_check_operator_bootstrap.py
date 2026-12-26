"""Synthetic crossed panels, with literal path-by-column resampling as oracle."""
from copy import deepcopy
from hashlib import sha256
from random import Random
from unittest import TestCase

from scripts.evidence_lab import check_operator_bootstrap as check


def panel(k=10, n=50):
    rng = Random(1540)
    return {f"c{i}": [[0 if i == 0 else rng.randrange(-600, 601) + (i-5)*6
                        for _ in range(n)] for _ in range(12)] for i in range(k)}


def literal(columns, unit, draws):
    rng = Random(852013)
    n = len(next(iter(columns.values()))[0])
    sampled = {key: [] for key in columns}
    for _ in range(draws):
        parents = [rng.randrange(12) for _ in range(12)]
        groups = [rng.randrange(n) for _ in range(n)]
        for key, rows in columns.items():
            sampled[key].append(sum(rows[p][i] for i in groups for p in parents))
    reports = {}
    for key, rows in columns.items():
        values = sampled[key]
        ordered = sorted(values)
        ends = []
        for q in (.025/46, 1-.025/46):
            position = (draws-1)*q
            first = int(position)
            fraction = position-first
            other = min(first+1, draws-1)
            ends.append(((1-fraction)*ordered[first]+fraction*ordered[other])/(12*n*unit))
        digest = sha256()
        for value in values:
            digest.update(b"%d\n" % value)
        reports[key] = dict(pp=sum(sum(r) for r in rows)/(12*n*unit), adjusted=ends,
                            positive=sum(x > 0 for x in values), negative=sum(x < 0 for x in values),
                            zero=values.count(0), draw_sha256=digest.hexdigest())
    return reports


class IndependentBootstrapTest(TestCase):
    def test_both_shapes_and_fresh_stream(self):
        for k, n in ((10, 50), (13, 59)):
            columns = panel(k, n)
            reports = literal(columns, 32000, 91)
            before = deepcopy((columns, reports))
            result = check.verify(columns, 32000, reports, draws=91)
            self.assertEqual(result["draw_hashes_verified"], k)
            self.assertEqual(result["groups"], n)
            self.assertEqual(result["family"], 46)
            self.assertLess(result["max_abs_error"], 1e-11)
            self.assertEqual(check.verify(columns, 32000, reports, draws=91), result)
            self.assertEqual(before, (columns, reports))

    def test_repeated_parent_and_fractional_tails(self):
        rows = [[i-7, i*i] for i in range(12)]
        table = check._subsets(rows[:6]) + check._subsets(rows[6:])
        for draw in ([11]*12, [3]*7+[7]*5, [0, 1, 3, 8]*3, list(range(12))):
            for j in range(2):
                self.assertEqual(sum(table[m][j]*w for m, w in check._parts(draw)),
                                 sum(rows[i][j] for i in draw))
        self.assertEqual(check._quantile([-1840, 0, 1840], 1), -1838)
        self.assertEqual(check._quantile([-1840, 0, 1840], 1839), 1838)
        self.assertEqual(check._quantile(list(range(1841)), 1839), 1839)

    def test_tampering(self):
        columns = panel()
        reports = literal(columns, 40, 27)
        for label, change in (
            ("Draw hash", lambda row: row.update(draw_sha256="0"*64)),
            ("Draw signs", lambda row: row.update(positive=1, zero=26)),
            ("pp", lambda row: row.update(pp=1e-11)),
            ("lower", lambda row: row["adjusted"].__setitem__(0, -1e-10)),
            ("upper", lambda row: row["adjusted"].__setitem__(1, 1e-10)),
        ):
            changed = deepcopy(reports)
            change(changed["c0"])
            with self.assertRaisesRegex(ValueError, label):
                check.verify(columns, 40, changed, 27)
        columns["c1"][3][4] += 1
        with self.assertRaisesRegex(ValueError, "Draw hash"):
            check.verify(columns, 40, reports, 27)

    def test_malformed(self):
        columns = panel()
        report = literal(columns, 1, 2)
        for change in (
            lambda a: a["c1"].pop(),
            lambda a: a["c1"][3].append(0),
            lambda a: a["c0"][0].__setitem__(3, False),
            lambda a: a["c1"][0].__setitem__(1, 0.5),
            lambda a: a.pop("c3"),
        ):
            changed = deepcopy(columns)
            change(changed)
            with self.assertRaises(ValueError):
                check.verify(changed, 1, report, 2)
        for unit, draws in ((0, 2), (True, 2), (1, 0), (1, 3)):
            with self.assertRaises(ValueError):
                check.verify(columns, unit, report, draws)
        report["c0"]["adjusted"][0] = float("nan")
        with self.assertRaises(ValueError):
            check.verify(columns, 1, report, 2)
