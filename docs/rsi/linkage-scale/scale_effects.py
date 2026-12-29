"""Common resampling and decisions for the prespecified 53 plus four comparisons."""

from fractions import Fraction
import scale_cohort  # noqa: F401 - resolve the earlier numerical modules
import contrasts as c
from experience import ARMS
from transport import need

FAMILY = 57
CUTOFF = Fraction(1, 20 * FAMILY)
HANDOFF_DEN = 3 * c.DEN
METHODS = ("journals", "blocks", "crossed")
EXTRA = (
    "successor/common",
    "successor/vs_reassigned",
    "successor/vs_absent",
    "successor/authority",
)


def handoff(decisions):
    """For each reviewer, compare G4 and G3 on the same three G5 decisions.

    Every forced entry is a pair of exact utility numerators on the
    24-by-four denominator rescaled to c.DEN. The three sources enter
    with equal weight. No exposure contributes zero to the authority effect.
    """
    need(set(decisions) == set(ARMS))
    delta = dict.fromkeys(ARMS, 0)
    exercised = 0
    for source in ARMS:
        item = decisions[source]
        need(set(item) == {"actor", "forced", "native"})
        need(set(item["forced"]) == set(ARMS))
        actor = item["actor"]
        need(type(actor) is int and 0 <= actor <= 4)
        need(type(item["native"]) is int and 0 <= item["native"] <= c.DEN)
        for reviewer in ARMS:
            old, new = item["forced"][reviewer]
            need(all(type(x) is int and 0 <= x <= c.DEN for x in (old, new)))
            gain = new - old
            delta[reviewer] += gain
            if reviewer == source and actor == 4:
                need(new == item["native"])
                if source == "matched":
                    exercised = 3 * gain
    target = delta["matched"]
    return dict(
        zip(
            EXTRA,
            (target, target - delta["reassigned"], target - delta["absent"], exercised),
            strict=True,
        )
    )


def contrasts(subject, last):
    """Subject covers G0 through G4 only, even for a five-generation archive."""
    effects = c.panel(subject)
    if last is not None:
        effects.update(handoff(last))
    need(len(effects) == (53 if last is None else FAMILY))
    return effects


def intervals(sorted_values, denominator):
    def endpoint(level):
        q = c.quantile(sorted_values, level)
        return [q.numerator, q.denominator * denominator]

    return dict(
        adjusted=endpoint(CUTOFF), lo=endpoint(Fraction(1, 40)), hi=endpoint(Fraction(39, 40))
    )


def names_for(generations):
    need(type(generations) is int and generations in (4, 5))
    # Use the registered ordering even after a sorted JSON serialization.
    empty = (0,) * 5
    stub = {k: dict.fromkeys(c.TARGET, empty) for k in ARMS}
    stub["matched"].update(dict.fromkeys(c.PATHS, empty), selectors=dict.fromkeys(c.CHECKS, 0))
    return tuple(c.panel(stub)) + (() if generations == 4 else EXTRA)


def verdict(findings, n):
    # Use the original primary scale for the resolution checks.
    base = {}
    for name, val in findings.items():
        if name not in EXTRA:
            base[name] = val
    need(set(base) == set(names_for(4)))
    first = c.decision(base, n)
    present = set(findings).intersection(EXTRA)
    need(not present or len(present) == 4)
    result = dict(base=first, handoff=None, joint=None)
    if present:
        unsupported = [k for k in EXTRA if not findings[k]["passes"]]
        resolution = {
            k: findings[k]["total"] >= HANDOFF_DEN * 8 * n // 200 for k in (EXTRA[0], EXTRA[-1])
        }
        result.update(
            handoff=dict(unsupported=unsupported, reaches_resolution=resolution),
            joint=first["sustained"] and not unsupported,
        )
    return result


def summarize(points, generations, draws):
    need(type(generations) is int and generations in (4, 5))
    need(len(points) == 8 and len(points[0]) > 1)
    n = len(points[0])
    names = names_for(generations)
    width = 53 if generations == 4 else FAMILY
    need(len(names) == width and (tuple(names[53:]) == (() if generations == 4 else EXTRA)))
    need(all(len(r) == n for r in points))
    need(all(v.keys() == set(names) for r in points for v in r))
    raw = [[[row[key] for key in names] for row in block] for block in points]
    need(all(type(v) is int and abs(v) <= 8 * c.DEN for row in raw for col in row for v in col))
    sampled = c.bootstrap(raw, draws, c.RANDOM_SEED)
    sampled.sort(axis=1)
    findings = {}
    for index, name in enumerate(names):
        denom = (HANDOFF_DEN if name in EXTRA else c.DEN) * 8 * n
        table = [[v[name] for v in b] for b in points]
        summary = c.point_summary(table)
        tails = {key: intervals(sampled[i, :, index], denom) for i, key in enumerate(METHODS)}
        passed = (
            all(q["adjusted"][0] > 0 for q in tails.values())
            and summary["signs"][0] >= 6
            and summary["worst_without_block"] > 0
            and summary["worst_without_journal"] > 0
        )
        findings[name] = dict(summary, denominator=denom, intervals=tails, passes=bool(passed))
    return dict(
        family=FAMILY,
        alpha=[CUTOFF.numerator, CUTOFF.denominator],
        seed=c.RANDOM_SEED,
        draws=draws,
        blocks=8,
        journals=n,
        generations=generations,
        estimable=width,
        effects=findings,
        decision=verdict(findings, n),
    )


def estimate(points, generations):
    need(len(points) == 8 and 104 <= len(points[0]) <= 296)
    return summarize(points, generations, c.REPLICATES)
