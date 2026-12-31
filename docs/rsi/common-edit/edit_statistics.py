"""Analysis of independent journal groups crossed with twelve editor histories."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from math import lcm

import numpy as np

from literature_http import need, sha
import edit_contrasts as tests
from panel_inference import draw, bootstrap, omitted

DIM = len(tests.TESTS)
UNIT = tests.UNIT
SEED = {"keyword": 260612, "title": 260613}
WRITERS = 12
DRAWS = 50000
QUANTILES = [20, 1250, 48749]
MODES = ("writer", "journal", "crossed")


@dataclass(frozen=True, slots=True)
class Panel:
    endpoint: str
    groups: tuple
    omit: tuple

    def __post_init__(self):
        need(self.endpoint in SEED and type(self.groups) is type(self.omit) is tuple)
        need(len(self.groups) == len(self.omit) >= 48 and len(set(self.groups)) >= 24)
        need(all(type(k) is int and k >= 0 for k in self.groups))
        need(all(type(k) is bool for k in self.omit) and self.omit.count(False) >= 24)
        need(max(Counter(self.groups).values()) <= 6 and len(self.parts(True)) >= 12)

    def parts(self, clean=False):
        need(type(clean) is bool)
        result = {}
        for i, (journal, remove) in enumerate(zip(self.groups, self.omit, strict=True)):
            if not clean or not remove:
                result.setdefault(journal, []).append(i)
        return [result[g] for g in sorted(result)]

    def table(self, values, clean=False):
        need(values.dtype == np.int64 and values.ndim == 3 and values.shape[1] == len(self.groups))
        need(values.shape[0] in (1, 6, 12) and values.shape[2] > 0)
        need(int(values.min()) >= -96 * UNIT and int(values.max()) <= 96 * UNIT)
        sets = self.parts(clean)
        width = lcm(*(len(ids) for ids in sets))
        need(len(sets) * width * WRITERS * UNIT * 96 < 2**62)
        summed = [values[:, ids, :].sum(axis=1) * (width // len(ids)) for ids in sets]
        return np.stack(summed, axis=1), width * UNIT

    def means(self, values, clean=False):
        table, unit = self.table(values, clean)
        return table.sum(axis=(0, 1)), table.shape[0] * table.shape[1] * unit

    def indices(self):
        return draw(WRITERS, 260611, DRAWS), draw(len(self.parts()), SEED[self.endpoint], DRAWS)


def rational(total, denominator):
    return float(Fraction(int(total), int(denominator)))


def points(summary):
    data, den = summary
    return [rational(v, den) for v in data]


def limits(samples, den):
    need(samples.shape == (DRAWS, DIM) and samples.dtype == np.int64)
    percentiles = np.partition(samples, QUANTILES, axis=0)[QUANTILES]
    return [dict(lower=rational(v, den), low95=rational(a, den), high95=rational(b, den))
            for v, a, b in percentiles.T]


def decide(v, den, test, clean, recent, delete, thresholds):
    need(len(thresholds) == len(MODES) and len(delete) == 2)
    return dict(effect=bool(v > 0 and (not test.minimum or 200 * int(v) >= den)),
                authors=bool(clean > 0), unaffected=bool(recent > 0),
                leave_out=all(entry["positive"] for entry in delete),
                quantiles=all(x["lower"] > 0 for x in thresholds))


def analyze(panel, values):
    need(values.shape == (WRITERS, len(panel.groups), DIM) and values.dtype == np.int64)
    need(int(values.min()) >= -4 * UNIT and int(values.max()) <= 4 * UNIT)
    cells, scale = panel.table(values)
    indices = panel.indices()
    samples = bootstrap(cells, indices)
    total, den = panel.means(values)
    clean, alt = panel.means(values, True)
    earlier, divisor = panel.means(values[:6])
    recent, num = panel.means(values[6:])
    leave = omitted(cells, scale)
    bounds = {k: limits(vals, den) for k, vals in zip(MODES, samples, strict=True)}
    table, passed = [], Counter()
    for j, test in enumerate(tests.TESTS):
        held = [part[j] for part in leave]
        ci = {k: v[j] for k, v in bounds.items()}
        reasons = decide(total[j], den, test, clean[j], recent[j], held, list(ci.values()))
        met = all(reasons.values())
        passed[test.group] += int(met)
        table.append(dict(group=test.group, name=test.description, estimate=rational(total[j], den),
                          lower_limit=0.005 if test.minimum else 0.0, first_six=rational(earlier[j], divisor),
                          last_six=rational(recent[j], num), no_shared_author=rational(clean[j], alt),
                          intervals=ci, omit_writer=held[0], omit_journal=held[1], checks=reasons, passed=met))
    full = Counter(t.group for t in tests.TESTS)
    return dict(endpoint=panel.endpoint, pairs=len(panel.groups), groups=len(panel.parts()),
                reduced_pairs=panel.omit.count(False), reduced_groups=len(panel.parts(True)),
                passes=dict(passed), all_passed={k: passed[k] == n for k, n in full.items()},
                scale=scale, indices=[sha(x.astype("<i8", copy=False).tobytes()) for x in indices],
                draws=[sha(x.astype("<i8", copy=False).tobytes()) for x in samples], tests=table)


def joint(data, distinct):
    need(len(data) == 2 and {d["endpoint"] for d in data} == set(SEED) and type(distinct) is bool)
    need(data[0]["indices"][0] == data[1]["indices"][0])
    need(data[0]["indices"][1] != data[1]["indices"][1])
    for d in data:
        need(len(d["tests"]) == DIM)
        for test, row in zip(tests.TESTS, d["tests"], strict=True):
            need(test.description == row["name"] and test.group == row["group"])
            need(row["passed"] == all(row["checks"].values()))
        for k in tests.GROUPS:
            within = [row["passed"] for row in d["tests"] if row["group"] == k]
            need(all(within) == d["all_passed"][k] and sum(within) == d["passes"][k])
    groups = {k: all(d["all_passed"][k] for d in data) for k in tests.GROUPS}
    edits = groups["ranking"] and groups["judgment"]
    decisions = edits and groups["history"] and groups["errors"]
    continuous = decisions and groups["sustained"] and distinct
    return dict(groups=groups, improvement=edits, decisions=decisions, sustained=continuous,
                system=continuous and groups["active"], adjacent_changed=distinct)
