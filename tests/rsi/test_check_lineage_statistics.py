"""Synthetic lineage bootstrap checks against literal Cartesian resampling."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from random import Random
from unittest import TestCase

from scripts.evidence_lab import check_lineage_statistics as check


RANKING = 1_440_000
SUPERVISION = 1_013_760_000


def matrices(count, n, unit):
    rng = Random(736)
    return {f"v{j}": [[0 if j == 0 else rng.randint(-unit, unit) + (j-3)*unit//10
                       for _ in range(n)] for _ in range(12)] for j in range(count)}


def reference(columns, unit, draws):
    rng = Random(852013)
    n = len(columns["v0"][0])
    denominator = 12*n*unit
    samples = {key: [] for key in columns}
    for _ in range(draws):
        p = [rng.randrange(12) for _ in range(12)]
        g = [rng.randrange(n) for _ in range(n)]
        for key, matrix in columns.items():
            samples[key].append(sum(matrix[path][group] for path in p for group in g))
    reports = {}
    for key, matrix in columns.items():
        values = samples[key]
        sorted_pp = sorted(x / denominator for x in values)
        bounds = []
        for probability in (0.025/84, 1 - 0.025/84):
            index = (draws-1) * probability
            lower = int(index)
            weight = index-lower
            upper = min(lower+1, draws-1)
            bounds.append((1-weight)*sorted_pp[lower] + weight*sorted_pp[upper])
        payload = ("\n".join(map(str, values))+"\n").encode("ascii")
        reports[key] = dict(pp=sum(sum(row) for row in matrix)/denominator, adjusted=bounds,
                            positive=sum(x > 0 for x in values), zero=values.count(0),
                            negative=sum(x < 0 for x in values), draw_sha256=sha256(payload).hexdigest(),
                            unrelated="supplementary diagnostic")
    return reports


class LineageStatisticsTest(TestCase):
    def test_both_years_both_families(self):
        total = 0
        for count, n, unit in ((31, 60, RANKING), (11, 10, SUPERVISION),
                               (31, 100, RANKING), (11, 16, SUPERVISION)):
            with self.subTest(n=n):
                columns = matrices(count, n, unit)
                reports = reference(columns, unit, 37)
                snapshot = deepcopy((columns, reports))
                result = check.verify(columns, unit, reports, draws=37)
                self.assertEqual((result["contrasts"], result["paths"], result["groups"],
                                  result["family"], result["draws"]), (count, 12, n, 84, 37))
                self.assertLess(result["max_abs_error"], 1e-11)
                self.assertEqual(result["draw_hashes_verified"], count)
                self.assertEqual(check.verify(columns, unit, reports, 37), result)
                self.assertEqual((columns, reports), snapshot)
                total += result["draw_hashes_verified"]
        self.assertEqual(total, 84)

    def test_exact_tail_indices(self):
        self.assertEqual(check._endpoints([-2]), (-2, -2))
        self.assertEqual(check._endpoints([-1, 2]),
                         (-1+Fraction(3, 3360), 2-Fraction(3, 3360)))
        self.assertEqual(check._endpoints(list(range(3361))), (1, 3359))
        self.assertEqual(check._endpoints(list(range(24000))),
                         (Fraction(23999, 3360), Fraction(23999*3359, 3360)))

    def test_contrast_and_receipt_changes_are_detected(self):
        columns = matrices(11, 10, SUPERVISION)
        summary = reference(columns, SUPERVISION, 27)
        for message, update in (
            ("Draw hash", dict(draw_sha256="0"*64)),
            ("Draw signs", dict(positive=1, zero=26)),
            ("pp", dict(pp=1e-11)),
            ("lower", dict(adjusted=[-1e-8, 0])),
            ("upper", dict(adjusted=[0, 1e-8])),
        ):
            with self.subTest(message=message):
                altered = deepcopy(summary)
                altered["v0"].update(update)
                with self.assertRaisesRegex(ValueError, message):
                    check.verify(columns, SUPERVISION, altered, 27)
        # Preserve the point estimate and change which paths receive each value.
        columns["v2"].reverse()
        with self.assertRaisesRegex(ValueError, "Draw hash"):
            check.verify(columns, SUPERVISION, summary, 27)

    def test_design_bounds_and_pairing(self):
        for count, n, unit in ((31, 59, RANKING), (31, 101, RANKING),
                               (11, 9, SUPERVISION), (11, 17, SUPERVISION),
                               (30, 60, RANKING), (12, 10, SUPERVISION)):
            columns = matrices(count, n, unit)
            with self.assertRaises(ValueError):
                check.verify(columns, unit, reference(columns, unit, 1), 1)
        columns = matrices(11, 12, SUPERVISION)
        reports = reference(columns, SUPERVISION, 1)
        check.verify(columns, SUPERVISION, reports, 1)
        for unit, draws in ((0, 1), (True, 1), (RANKING, 1), (253_440_000, 1), (SUPERVISION, False),
                            (SUPERVISION, 0), (SUPERVISION, 2)):
            with self.assertRaises(ValueError):
                check.verify(columns, unit, reports, draws)
        for edit in (lambda x: x["v1"].pop(), lambda x: x["v3"][7].append(0),
                     lambda x: x["v0"][4].__setitem__(0, False),
                     lambda x: x["v2"][5].__setitem__(0, 1.5)):
            altered = deepcopy(columns)
            edit(altered)
            with self.assertRaises(ValueError):
                check.verify(altered, SUPERVISION, reports, 1)

    def test_malformed_summary(self):
        columns = matrices(11, 10, SUPERVISION)
        reports = reference(columns, SUPERVISION, 1)
        for change in (dict(zero=True), dict(negative=-1, zero=2), dict(pp=float("nan")),
                       dict(adjusted=[0, float("inf")]), dict(adjusted=[1, -1]),
                       dict(adjusted=[0]), dict(draw_sha256=None)):
            altered = deepcopy(reports)
            altered["v0"].update(change)
            with self.assertRaises(ValueError):
                check.verify(columns, SUPERVISION, altered, 1)
        reports["other"] = reports.pop("v1")
        with self.assertRaises(ValueError):
            check.verify(columns, SUPERVISION, reports, 1)
