"""Descriptive support of the scheduled comparisons, computed without target labels."""
from collections import Counter
from functools import lru_cache
import json
from math import lcm
import os
from pathlib import Path
import sys

from analysis_tables import ARMS, PANELS, SAMPLES, VENUES, ROOT, artifact, check, csv_bytes, deliver, reviewed
from paired_comparisons import TESTS, UNITS
from recount import comparison, selections
from verify_usage import contents, encode, valid

FEATURES = "9071a846ac3311428c79c5f0a676484c9875cfd90dd6f2a1b159f4e611897a89"
WIDTH = 80
TITLES = tuple(x.name for x in TESTS)
TEST_MASK = int("52d09" * 4, 16)
WEIGHTS = (("full", False), ("author_screen", True))


@lru_cache(maxsize=2048)
def indices(mask):
    check(type(mask) is int and 0 <= mask < (1 << WIDTH) and mask.bit_count() == 16)
    return tuple(j for j in range(WIDTH) if (mask >> j) & 1)


def coefficient(terms):
    """Coefficients of the 80 unknown binary outcomes in units of 1/384."""
    weights = Counter()
    for left, right in terms:
        check(len(left) == len(right) and len(left) in (1, 3, 4, 8, 12))
        k = 24 // len(left)
        for take, reference in zip(left, right, strict=True):
            weights[take] += k
            weights[reference] -= k
    cells = [0] * WIDTH
    for mask, factor in weights.items():
        if factor:
            for col in indices(mask):
                cells[col] += factor
    check(sum(cells) == 0)
    return cells


def capacity(coef):
    check(sum(coef) == 0)
    return sum(max(v, 0) for v in coef)


def applied(row, mask):
    return sum(value for j, value in enumerate(row) if mask >> j & 1)


def decompose(record):
    picks = selections(record)
    simple = list(comparison(picks).values())
    check(simple == list(record["bounds"]))
    probe = comparison(picks, TEST_MASK)
    check(tuple(probe) == TITLES)
    rows = []
    for k, test in enumerate(TESTS):
        vector = coefficient((picks[left], picks[right]) for left, right in test.pairs)
        check(applied(vector, TEST_MASK) == probe[test.name])
        check(capacity(vector) <= simple[k])
        rows.append(vector)
    return simple, rows


class Envelope:
    """Share each unknown label across menus, turns and writers for the same article."""

    def __init__(self):
        self.n = 0
        self.raw = [0] * len(TESTS)
        self.separate = [0] * len(TESTS)
        self.joint = [[0] * WIDTH for _ in TESTS]

    def update(self, record):
        loose, coeff = decompose(record)
        for j, row in enumerate(coeff):
            self.raw[j] += loose[j]
            self.separate[j] += capacity(row)
            for k, value in enumerate(row):
                self.joint[j][k] += value
        self.n += 1

    def bounds(self, k):
        check(self.n == 12)
        exact = capacity(self.joint[k])
        check(0 <= exact <= self.separate[k] <= self.raw[k] <= self.n * 4 * UNITS)
        return self.raw[k], self.separate[k], exact


def layout(groups, panel, screen):
    selected = {j: v for j, (role, v, _, overlap) in enumerate(groups)
                if role == panel and not (screen and overlap)}
    sizes = Counter(selected.values())
    check(len(selected) == SAMPLES[panel] // 12 - ({"same": 15, "other": 5}[panel] if screen else 0))
    check(1 < len(sizes) <= VENUES[panel] and (screen or len(sizes) == VENUES[panel]))
    mult = lcm(*sizes.values())
    weights = {key: mult // sizes[value] for key, value in selected.items()}
    check(sum(weights.values()) == mult * len(sizes))
    return weights, len(sizes)


def estimates(groups, saved, scope):
    for panel in PANELS:
        for view, screen in WEIGHTS:
            weights, journals = layout(groups, panel, screen)
            divisor = sum(weights.values()) * 12 * UNITS
            for k, test in enumerate(TESTS):
                cells = [(weight, *saved[key].bounds(k)) for key, weight in weights.items()]
                raw, local, joint = (sum(value[0] * value[i] for value in cells) for i in range(1, 4))
                if not screen:
                    prior = scope[panel]["comparisons"][k]
                    check(prior["test"] == test.name and prior["numerator"] * divisor == raw * prior["denominator"])
                minimum = test.threshold and not screen
                excluded = joint * 200 < divisor if minimum else joint == 0
                yield [panel, view, test.name, len(weights), journals, raw / divisor, local / divisor,
                       joint / divisor, joint, divisor, sum(x[3] > 0 for x in cells), minimum, excluded]


def private(relative, key):
    home = Path(os.environ["VF2_AUDIT_AUX"]) / "index25"
    check(home.is_absolute() and home.resolve() == home and ".." not in Path(relative).parts)
    check((home / relative).is_relative_to(home))
    raw = contents(home / relative, key)
    data = json.loads(raw)
    check(encode(data) == raw)
    return data


def materials(review):
    key, (scope, _, _) = reviewed(review)
    routes = artifact("routes.lock", key)
    support = artifact("support.lock", routes["support"])
    check(support["features"] == FEATURES and support["role"] == "observations")
    features = artifact("features.lock", FEATURES)
    groups = private("word_shapes_groups.json", features["panels"]["groups"])
    check(len(groups) == 301 and len({row[1] for row in groups}) == 161)
    ids = [j for j, row in enumerate(groups) if row[0] in PANELS]
    check(len(ids) == 226)
    return groups, ids, routes["digests"], scope


def records(ids, digests):
    check(len(digests) == 12)
    for b, key in enumerate(digests):
        rows = private(f"sealed25/writer-{b:02}.json", key)
        yield from zip(ids, rows, strict=True)


def calculate(review):
    groups, ids, seals, scope = materials(review)
    saved = {key: Envelope() for key in ids}
    for key, record in records(ids, seals):
        saved[key].update(record)
    rows = list(estimates(groups, saved, scope))
    check(len(rows) == 128)
    return {"article_bounds.csv": csv_bytes(
        "panel sample test pairs journals pairwise within_writer shared_labels numerator denominator "
        "pairs_nonzero minimum_005 excluded", rows)}


def run(args):
    check(len(args) == 2 and args[0] in ("--record", "--check") and valid(args[1]))
    create = args[0] == "--record"
    if create:
        check(all(not (ROOT / name).exists() for name in ("target.lock", "results.lock", "outcomes.json")))
    deliver(calculate(args[1]), create)


if __name__ == "__main__":
    run(sys.argv[1:])
