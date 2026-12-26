"""Synthetic screening design stress test. No external inputs, titles or model calls.

Run with python -E -S -B feasibility.py to print JSON, or append --save to
write the same report next to this script. Only Python's standard library is used.
"""
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path
from random import Random
from statistics import NormalDist
import sys


TOTAL = 3800
POSITIVE = 304
PATHS = 12
SEED = 76129
BLOCKS = (30, 60, 90, 120, 150, 180, 240, 300, 420, 600, 900, 1200)
BANDS = (1, 2, 4, 10)
TARGET = .01
NORMAL = NormalDist()


def universe():
    """Synthetic integer IDs in three journals, with exactly 8% positive overall."""
    ids = list(range(TOTAL))
    rng = Random(SEED)
    positive = set(rng.sample(ids, POSITIVE))
    # Consecutive 30-title units each contain ten observations from each journal.
    # A title never changes journal, block or order between ranking repetitions.
    return ids, positive


def quota(block, bands):
    """Journal by within-block position quantile. Rotate remainders conceptually.

    For these block sizes the journals balance exactly. The order of tied
    fractional remainders does not affect the reported number of empty cells.
    """
    slots = block//10
    cells = 3*bands
    journal = block//3
    sizes = [journal//bands + (k < journal % bands) for k in range(bands)]*3
    seats = [n//10 for n in sizes]
    missing = slots-sum(seats)
    for i in sorted(range(cells), key=lambda i: -(sizes[i] % 10))[:missing]:
        seats[i] += 1
    assert sum(sizes) == block and sum(seats) == slots
    return dict(cells=cells, exact_tenth_in_every_cell=all(n % 10 == 0 for n in sizes),
                reads_if_floor_each=sum(n//10 for n in sizes), empty_after_apportionment=seats.count(0),
                minimum_cell_reads=min(seats), maximum_cell_reads=max(seats))


def no_positive(n):
    return math.prod((TOTAL-POSITIVE-i)/(TOTAL-i) for i in range(n))


def simulate(ids, positive, block):
    """Illustrate ties and ID reuse under two independent random rankings.

    Rankers see no labels. Draw exactly 10% per journal. Random repetitions
    share the same title identities, positive labels and consecutive blocks.
    """
    slots, episodes = block//10, TOTAL//(3*block)
    seen_bc, seen_c = set(), set()
    trial_signs = Counter(positive=0, negative=0, tied=0)
    for path in range(PATHS):
        rng = Random(SEED+10000*block+path)
        for index in range(3*episodes):
            current = ids[block*index:block*(index+1)]
            successes = []
            for _ in range(2):
                read = {v for j in range(3) for v in rng.sample(current[j::3], slots//3)}
                assert len(read) == slots
                successes.append(len(read & positive))
                if index % 3:
                    seen_bc.update(read)
                if index % 3 == 2:
                    seen_c.update(read)
            difference = successes[1]-successes[0]
            trial_signs["positive" if difference > 0 else "negative" if difference < 0 else "tied"] += 1
    denominator = 3*episodes*PATHS
    assert sum(trial_signs.values()) == denominator
    assert len(seen_bc) <= 2*episodes*block and len(seen_c) <= episodes*block
    return dict(repeated_block_measurements=denominator, sign_counts=dict(trial_signs),
                tie_fraction=trial_signs["tied"]/denominator,
                repeated_bc_reads_both_rules=2*2*slots*episodes*PATHS,
                distinct_bc_titles_seen_both_rules=len(seen_bc),
                distinct_c_titles_seen_both_rules=len(seen_c))


def design(ids, positive, block):
    slots, episodes = block//10, TOTAL//(3*block)
    return dict(block=block, episodes=episodes, discarded=TOTAL-3*episodes*block,
                slots=slots, precision_step_pp=100/slots,
                c_slots=episodes*slots, bc_slots=episodes*slots*2,
                bc_step_pp=100/(2*episodes*slots), expected_random_hits_per_block=.08*slots,
                probability_no_random_hits=no_positive(slots),
                quotas={str(q): quota(block, q) for q in BANDS},
                # Nominal tail sizes assume exact fixed counts. Equal scores may tie at the cutoff.
                tail_episodes={str(p): episodes*p//100 for p in (5, 10, 25, 50)},
                thirds_scenario=episodes//3,
                simulated=simulate(ids, positive, block))


def student_quantile(probability, df=11):
    """Positive Student t quantile via integral of cos(theta)**(df-1)."""
    def integral(theta):
        sine, cosine = math.sin(theta), math.cos(theta)
        value = theta if df % 2 else sine
        for k in range(2 if df % 2 else 3, df, 2):
            value = (sine*cosine**(k-1)+(k-1)*value)/k
        return value
    left, right = 0., math.pi/2
    area = (2*probability-1)*integral(right)
    for _ in range(64):
        midpoint = (left+right)/2
        if integral(midpoint) < area:
            left = midpoint
        else:
            right = midpoint
    return math.sqrt(df)*math.tan((left+right)/2)


@lru_cache(maxsize=None)
def sign_cutoff(m, k):
    """Largest lower-tail count passing the exact two-sided symmetric sign test."""
    cumulative = 0
    for i in range(m//2+1):
        cumulative += math.comb(m, i)
        if 40*k*cumulative > 2**m:  # 2*cumulative/2**m > .05/k
            return i-1
    return m//2


def binomial(n, i, p):
    return math.comb(n, i)*p**i*(1-p)**(n-i)


def exact_paired_power(n, q, k):
    """Condition on m discordances, with directions biased by the assumed effect."""
    sign_prob = (q+TARGET)/(2*q)
    power = 0.
    for m in range(1, n+1):
        cutoff = sign_cutoff(m, k)
        if cutoff >= 0:
            conditional = sum(binomial(m, i, sign_prob)+binomial(m, m-i, sign_prob)
                              for i in range(cutoff+1))
            power += binomial(n, m, q)*conditional
    return power


def power_scenario(n, k, q=None):
    """Two-sided tests of no difference. All rates are proportions until marked pp."""
    p0, p1 = .08, .08+TARGET
    z, z80 = NORMAL.inv_cdf(1-.025/k), NORMAL.inv_cdf(.8)
    if q is None:
        # Unpaired illustration, equal numbers of independent observations per arm.
        pooled = (p0+p1)/2
        var0, var1 = 2*pooled*(1-pooled), p0*(1-p0)+p1*(1-p1)
    else:
        assert abs(p1-p0) <= q <= min(p0+p1, 2-p0-p1)
        var0, var1 = q, q-TARGET**2
    threshold = z*math.sqrt(var0/n)
    se = math.sqrt(var1/n)
    normal_power = NORMAL.cdf((TARGET-threshold)/se)+NORMAL.cdf((-TARGET-threshold)/se)
    scale = z*math.sqrt(var0)+z80*math.sqrt(var1)
    n80 = math.ceil((scale/TARGET)**2)
    return dict(slots_per_policy=n, discordance=q, assumed_difference_pp=100*TARGET,
                standard_error_pp=100*se, half_width_null_pp=100*threshold,
                normal_power=normal_power, approximate_slots_for_80_percent_per_policy=n80,
                approximate_min_titles_for_bc=15*n80, approximate_min_titles_for_c=30*n80,
                exact_paired_power=None if q is None else exact_paired_power(n, q, k))


def family(k):
    alpha = .05/k
    critical = student_quantile(1-alpha/2)
    all_one_way = next(m for m in range(1, 40) if sign_cutoff(m, k) >= 0)
    path_sd = math.sqrt(PATHS)/(critical+NORMAL.inv_cdf(.8))
    return dict(comparisons=k, per_test_alpha=alpha, critical_z=NORMAL.inv_cdf(1-alpha/2),
                critical_t_11=critical,
                minimum_non_tied_units_for_exact_sign_test=all_one_way,
                maximum_minority_signs_with_12_non_ties=sign_cutoff(PATHS, k),
                approximate_path_sd_limit_pp_for_80_percent_without_document_noise=path_sd,
                scenarios=[power_scenario(n, k, q) for n in (126, 252)
                           for q in (None, .02, .05, .10, .15)])


def main():
    assert abs(student_quantile(.975)-2.20098516008295) < 1e-10
    assert sign_cutoff(7, 4) == -1 and sign_cutoff(8, 4) == 0
    ids, positive = universe()
    designs = [design(ids, positive, b) for b in BLOCKS]
    assert max(r["bc_slots"] for r in designs) == 252
    assert all(r["bc_slots"] <= TOTAL/15 for r in designs)
    return dict(synthetic=True, seed=SEED, titles=TOTAL, positives=POSITIVE,
                journal_sizes=[len(ids[j::3]) for j in range(3)], trajectories=PATHS,
                designs=designs, families=[family(k) for k in (4, 48)],
                notes=[
                    "No empirical observations. Two random rankers use a shared fixed synthetic universe.",
                    "One independent opportunity needs disjoint A, B, C blocks. A informs selection. "
                    "B and C are scored. Each ranker reads exactly one tenth per journal in each block. "
                    "Repeated trajectories see the same documents. Changing block size reuses the universe.",
                    "Quantile bands partition positions separately inside each journal. Their allocation "
                    "is illustrative. Tail sizes are per single tail and ignore boundary ties. Thirds "
                    "are a balanced conditional-error scenario, not observed counts.",
                    "Family 4 covers three errors and an overall comparison across paths. Family 48 is "
                    "a separate scenario for formal claims for every path and endpoint. Exact sign tests "
                    "assume independent symmetric signs. Ties cannot add information to that test.",
                    "t(11) is a path-only approximation for independent paired trajectory differences. "
                    "It cannot estimate generalization across new documents or shared policy histories.",
                    "Illustrative hit probabilities 8% and 9% concern individual reading slots. "
                    "Population prevalence alone does not imply either retrieval precision. Paired "
                    "discordance q assumes independently matched binary outcomes, not interchangeable "
                    "or independent repeated ranker evaluations. Conditional selection errors may have "
                    "different denominators and rates. Clustering and rare support reduce precision.",
                    "Power is for superiority over zero at a true difference of one pp. A lower bound "
                    "above one pp requires a true effect larger than one pp. Normal planning counts use "
                    "the upper-tail 80% approximation and ideal full use of title capacity. Exact paired "
                    "power integrates a two-sided sign test over a binomial number of discordant slots."
                ])


if __name__ == "__main__":
    result = main()
    report = json.dumps(result, allow_nan=False, indent=2)
    if sys.argv[1:] == ["--save"]:
        Path(__file__).with_name("synthetic_report.json").write_text(report+"\n", encoding="utf8")
        for f in result["families"]:
            print("Family", f["comparisons"], "t(11)", f["critical_t_11"],
                  "minimum signs", f["minimum_non_tied_units_for_exact_sign_test"],
                  "max minority", f["maximum_minority_signs_with_12_non_ties"],
                  "path SD", f["approximate_path_sd_limit_pp_for_80_percent_without_document_noise"])
            for r in f["scenarios"]:
                print(*(r[k] for k in ("slots_per_policy", "discordance", "half_width_null_pp",
                                       "normal_power", "exact_paired_power",
                                       "approximate_slots_for_80_percent_per_policy")))
        for d in result["designs"]:
            print(d["block"], d["episodes"], d["bc_slots"],
                  round(d["simulated"]["tie_fraction"], 3),
                  d["simulated"]["distinct_bc_titles_seen_both_rules"])
    else:
        print(report)
