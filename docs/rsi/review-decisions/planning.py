"""Planning scenarios. No access to reference or outcome data."""
from itertools import product
from math import sqrt
from statistics import NormalDist


def standard_error(components, sequences, sd_component, sd_sequence, sd_pair):
    """Crossed random effects, with only the interaction averaged over both axes."""
    if min(components, sequences) < 1 or min(sd_component, sd_sequence, sd_pair) < 0:
        raise ValueError("counts or dispersions")
    v = sd_component**2 / components + sd_sequence**2 / sequences
    return sqrt(v + sd_pair**2 / (components * sequences))


def planning_gap(contrasts=8, alpha=.05, beta=.1):
    # Union bounds, no independence assumption between contrasts.
    if contrasts <= 0 or not 0 < alpha < .5 or not 0 < beta < .5:
        raise ValueError("planning parameters")
    quantile = NormalDist().inv_cdf
    return quantile(1-alpha/(2*contrasts)) + quantile(1-beta/contrasts)


def grid():
    for n, margin in product((6,8), (1,2)):
        # Units are additional included citations per 100 inspected.
        cutoff = margin/planning_gap(n)
        yield dict(contrasts=n, margin=margin, upper_se=cutoff,
                   component30_sd=cutoff*sqrt(30), component44_sd=cutoff*sqrt(44),
                   seq6_sd=cutoff*sqrt(6), seq12_sd=cutoff*sqrt(12))


if __name__=="__main__":
    for row in grid():
        print(*[f"{k}={n:.6f}" for k,n in row.items()])
