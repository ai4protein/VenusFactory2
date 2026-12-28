"""Label-free paired precision scenarios for one evaluation partition.

The unit is an independent, equally weighted journal. Each assumed SD is
the standard deviation of journal-level paired differences, not of papers.
The Gaussian design sum of quantiles uses the favorable rejection tail
for 80% marginal power and a two-sided Bonferroni cutoff for four tests.
It does not guarantee joint power or estimate the SD from these counts.
Dependence across journals, finite-sample corrections and exclusions
after counting can change the precision attainable in a later study.
"""

from math import ceil, sqrt
from statistics import NormalDist


def plan(counts):
    """Return complete journal quotas and absolute detectable mean differences.

    Supply one positive integer per journal after filtering and deduplication.
    Positions count only the fixed quota from each qualifying journal.
    """
    if type(counts) not in (list, tuple) or any(type(n) is not int or n < 1 for n in counts):
        raise ValueError("Expected a list or tuple of positive integer journal counts")

    normal = NormalDist()
    multiplier = normal.inv_cdf(1 - 0.05 / (2 * 4)) + normal.inv_cdf(0.80)
    scales = {f"{sd:.2f}": multiplier * sd for sd in (0.04, 0.08, 0.12, 0.16)}
    result = {}
    for minimum in (24, 48, 96, 192):
        units = sum(n >= minimum for n in counts)
        result[str(minimum)] = {
            "units": units,
            "positions": units * minimum,
            "detectable": {key: value / sqrt(units) if units else None
                           for key, value in scales.items()},
            "needed": {key: ceil((value / 0.02) ** 2) for key, value in scales.items()},
        }
    return result
