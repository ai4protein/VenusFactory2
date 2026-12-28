"""Synthetic checks of joint chronological quotas and precision thresholds."""

from importlib.util import module_from_spec, spec_from_file_location
from math import sqrt
from pathlib import Path
from statistics import NormalDist
import unittest


_spec = spec_from_file_location("_local_capacity", Path(__file__).with_name("verify_capacity.py"))
_checker = module_from_spec(_spec)
_spec.loader.exec_module(_checker)


def _plan(counts):
    z = NormalDist().inv_cdf(0.99375) + NormalDist().inv_cdf(0.80)
    expected_n = {"0.04": 45, "0.08": 179, "0.12": 402, "0.16": 714}
    return {str(size): dict(units=n, positions=n*size, needed=expected_n.copy(),
                            detectable={k: z*float(k)/sqrt(n) if n else None for k in expected_n})
            for size, n in zip((24, 48, 96, 192), counts, strict=True)}


def _summary(n, papers, regular, strict):
    return dict(journals=n, papers=papers, regular=_plan(regular), strict=_plan(strict),
                unrelated_field="ignored")


def fixture():
    # All expected capacities below are specified by hand.
    groups = dict(
        fit=[[[1800, 8], [1910, 8], [2026, 8]], [[1999, 48]]],
        development=[[[2001, 12], [2002, 4], [2003, 12]]],
        calibration=[],
        evaluation=[
            [[1991, 64], [1992, 68], [1993, 64]],
            [[1994, 16], [1995, 16], [1996, 16], [1997, 16], [1998, 32]],
            [[1994, 16], [1995, 16], [1996, 16]],
            [[2000, 23]],
            [[2000, 23]],
        ],
    )
    results = dict(
        fit=_summary(2, 72, (2, 1, 0, 0), (1, 0, 0, 0)),
        development=_summary(1, 28, (1, 0, 0, 0), (0, 0, 0, 0)),
        calibration=_summary(0, 0, (0,)*4, (0,)*4),
        evaluation=_summary(5, 386, (3, 3, 2, 1), (3, 3, 2, 1)),
    )
    return groups, results


class VerifyTests(unittest.TestCase):
    def test_synthetic(self):
        self.assertIsNone(_checker.verify(*fixture()))

    def test_joint_cuts(self):
        # Each outer interval can have 12 papers. The middle has only four.
        groups, results = fixture()
        results["development"]["strict"] = _plan((1, 0, 0, 0))
        with self.assertRaises(ValueError):
            _checker.verify(groups, results)

    def test_no_splitting_years(self):
        groups, results = fixture()
        groups["fit"][0] = [[1900, 8], [1901, 16]]
        with self.assertRaises(ValueError):
            _checker.verify(groups, results)

    def test_bad_calendar(self):
        for replacement in ([], [[1800, 0]], [[1850, True]], [[1850, 1.5]], [[1850]],
                            [[1810, 4], [1809, 20]], [[2000, 8], [2000, 8], [2001, 8]],
                            [[1799, 8], [1880, 8], [1990, 8]], [[2027, 24]]):
            groups, results = fixture()
            groups["fit"][0] = replacement
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                _checker.verify(groups, results)

    def test_invalid_result(self):
        for path, value in [
            (("fit", "papers"), 71),
            (("development", "journals"), True),
            (("evaluation", "strict", "192", "positions"), 196),
            (("evaluation", "regular", "96", "units"), 1),
            (("evaluation", "strict", "24", "needed", "0.08"), 178),
            (("calibration", "regular", "24", "detectable", "0.12"), 0),
            (("fit", "strict", "24", "detectable", "0.16"), float("nan")),
            (("fit", "strict", "24", "detectable", "0.16"), 10**500),
            (("fit", "regular", "48", "detectable", "0.04"), None),
        ]:
            groups, results = fixture()
            target = results
            for name in path[:-1]:
                target = target[name]
            target[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                _checker.verify(groups, results)

    def test_missing_field(self):
        groups, results = fixture()
        del results["calibration"]["strict"]["96"]["needed"]["0.04"]
        with self.assertRaises(ValueError):
            _checker.verify(groups, results)

    def test_roundoff(self):
        groups, results = fixture()
        values = results["evaluation"]["strict"]["48"]["detectable"]
        values["0.04"] += 1e-12
        _checker.verify(groups, results)
        values["0.04"] += 1e-8
        with self.assertRaises(ValueError):
            _checker.verify(groups, results)


if __name__ == "__main__":
    unittest.main()
