"""Translate the prospectively fixed contrasts into integer sums.

Every comparison is oriented so a positive value favors improvement.
Losses and excess costs enter in millionths. Event counts are unscaled.
"""
from collections import Counter
from dataclasses import dataclass

import alert_aggregate as stats
from source import require
import routing


MARGIN = 0.002
UNITS = 1_000_000
MAIN = "matched"
OTHERS = ("ordinary", "displaced", "withheld")
SCORES = ("A", "T", "D", "J", "E")


@dataclass(frozen=True, slots=True)
class Comparison:
    name: str
    family: str
    rule: str
    terms: tuple
    scale: int
    sensitivity: bool

    def __post_init__(self):
        require(self.name and self.family and self.terms)
        require(self.rule in ("margin", "improve", "preserve", "describe"))
        require((self.family == "descriptive") == (self.rule == "describe"))
        require(self.scale in (1, 1000, UNITS, UNITS*10) and type(self.sensitivity) is bool)
        for metric, number, arm, multiplier in self.terms:
            require(type(multiplier) is int and multiplier)
            if arm == "fixed":
                require(number == 0 and metric in stats.FIXED)
            else:
                require(arm in routing.ARMS and number in routing.ROUNDS and metric in stats.VARIABLE)

    def test(self, point, lower):
        if self.rule == "margin":
            return point >= MARGIN and lower > 0
        if self.rule == "improve":
            return lower > 0
        if self.rule == "preserve":
            return lower > -MARGIN
        return None

    def sums(self, table, b):
        return sum(w*table["fixed" if arm == "fixed" else stats.case(b, arm, g)][k]
                   for k, g, arm, w in self.terms)


def term(k, g, w, arm=MAIN):
    return k, g, arm, w


def baseline(k):
    return k, 0, "fixed", 1


def contrasts():
    items = []

    def add(key, family, rule, *terms, scale=UNITS, sensitivity=False):
        items.append(Comparison(key, family, rule, tuple(terms), scale, sensitivity))

    for metric in SCORES:
        main = "RQ3" if metric in ("A", "T", "D") else "RQ4" if metric == "J" else "succession"
        other = main if metric != "E" else "descriptive"
        u = 1 if metric in ("A", "T") else -1
        fifth = term(metric, 5, u)
        add(metric+"_G5_G1", main, "margin", fifth, term(metric, 1, -u), sensitivity=True)
        for arm in OTHERS:
            add(metric+"_G5_"+arm, main, "margin", fifth, term(metric, 5, -u, arm),
                sensitivity=arm == "ordinary")
        add(metric+"_G5_G3", main, "margin" if metric == "E" else "improve",
            fifth, term(metric, 3, -u), sensitivity=True)
        weights = ((1, -2), (2, -1), (4, 1), (5, 2))
        add(metric+"_slope", other, "improve" if metric != "E" else "describe",
            *(term(metric, j, u*w) for j, w in weights), scale=10*UNITS)
        for j in range(2, 6):
            add(f"{metric}_step_{j}", other, "preserve" if metric != "E" else "describe",
                term(metric, j, u), term(metric, j-1, -u))
        add(metric+"_G2_ordinary", "descriptive", "describe",
            term(metric, 2, u), term(metric, 2, -u, "ordinary"))
    for metric in ("A", "T"):
        add(metric+"_G5_positive", "RQ3", "improve", term(metric, 5, 1))
    add("C_G1_minus_G5", "RQ3", "preserve", term("C", 1, 1), term("C", 5, -1))
    for key in stats.cost.FIXED:
        for metric, family in (("D", "fixed"), ("E", "succession")):
            add(metric+"_against_"+key, family, "margin", baseline(key), term(metric, 5, -1))
    for key in ("keep", "install", "back", "prefix"):
        add("J_against_"+key, "RQ4", "margin", baseline(key), term("J", 5, -1))
    for key in ("M", "H"):
        add("J_against_"+key, "credit", "margin", term(key, 5, 1), term("J", 5, -1))
    for key in ("F", "P", "N", "U", "D"):
        add("E_against_"+key, "succession", "margin", term(key, 5, 1), term("E", 5, -1))
    for i, event in enumerate(stats.ERRORS):
        partner = stats.ERRORS[i ^ 1]
        for kind, field, scale, rule in (("rate", event, 1, "improve"),
                                        ("cost", "cost_"+event, UNITS, "improve"),
                                        ("complement", "cost_"+partner, UNITS, "preserve")):
            add(event+"_"+kind, "error_"+event, rule, term("J_"+field, 1, 1),
                term("J_"+field, 5, -1), scale=scale)
    for metric in ("movement", "product", "square"):
        add(metric+"_G5_G1", "descriptive", "describe", term(metric, 5, 1), term(metric, 1, -1),
            scale=1000 if metric == "movement" else UNITS)
    counts = Counter(z.family for z in items)
    require(counts["RQ3"] == 33 and counts["RQ4"] == 14 and counts["credit"] == 2)
    require(counts["fixed"] == 9 and counts["succession"] == 19)
    require(all(counts["error_"+event] == 3 for event in stats.ERRORS))
    require(len(set(v.name for v in items)) == len(items) and sum(t.sensitivity for t in items) == 15)
    return tuple(items)


def evidence(comparisons, table, estimates):
    """Failure of one required criterion prevents the corresponding claim."""
    require({c.name for c in comparisons} == estimates.keys())
    sections = {}
    common = table[stats.case(0, MAIN, 1)]
    for c in comparisons:
        estimate = estimates[c.name]
        result = c.test(estimate["point"], estimate["low"])
        if result is not None:
            sections.setdefault(c.family, {})[c.name] = bool(result)
    for event in stats.ERRORS:
        choice = event.split("_")[1]
        tests = sections["error_"+event]
        for direction in ("better", "worse"):
            key = direction+"_"+choice
            tests["coverage_"+key] = common["J_"+key] >= 20
    return {k: dict(passed=sum(row.values()), required=len(row), supported=all(row.values()),
                    failed=[name for name, status in row.items() if not status])
            for k, row in sections.items()}
