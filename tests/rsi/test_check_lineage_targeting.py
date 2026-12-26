"""Synthetic offer-level oracle for the aggregate targeting check."""
from copy import deepcopy
from fractions import Fraction
import json
from random import Random
from unittest import TestCase

from scripts.evidence_lab import check_lineage_targeting as check


def panel(blocks=3, seed=221):
    rng = Random(seed)
    rows, cells = [], {}
    for path in range(12):
        for b in range(blocks):
            for judge in ("blind", "mixed", "fixed", "g1", "g2", "g3", "g4", "g5"):
                total = Fraction()
                for donor in ("fixed", "blind", "mixed", "adaptive"):
                    for s in ("high", "low"):
                        n = rng.choice([0, 1, 2, 3, 5, 11, 19])
                        gains = [rng.randrange(-1200000, 1200001) for _ in range(n)]
                        decisions = [rng.randrange(2) for _ in gains]
                        chosen = [z for z, w in zip(gains, decisions) if w]
                        # Average saving under every cyclic reassignment of
                        # the withdrawal decisions. Each outcome receives
                        # each decision exactly once, including ties.
                        if n:
                            controls = [-sum(z*decisions[(i+r) % n] for i, z in enumerate(gains))
                                        for r in range(n)]
                            total += controls[0] - Fraction(sum(controls), n)
                        rows.append(dict(path=str(path+1), block=b+1, judge=judge, donor=donor,
                                         stratum=s, n=n, withdrawn=len(chosen), z=sum(gains),
                                         saved=-sum(chosen), helpful=sum(z < 0 for z in chosen),
                                         harmful=sum(z > 0 for z in chosen),
                                         positive=sum(z > 0 for z in gains), negative=sum(z < 0 for z in gains)))
                cells[path, b, judge] = total
    rng.shuffle(rows)
    return rows, cells


def literal(cells, blocks, draws):
    rng = Random(852014)
    samples = [(list(range(12)), list(range(blocks)))]
    for _ in range(draws):
        paths = [rng.randrange(12) for _ in range(12)]
        groups = [rng.randrange(blocks) for _ in range(blocks)]
        samples.append((paths, groups))
    result = {}
    for key in ("zero", "blind", "fixed", "g1", "mixed"):
        values = []
        for paths, groups in samples:
            raw = sum(cells[p, b, "g5"] - cells.get((p, b, key), 0) for p in paths for b in groups)
            values.append(float(raw/(1013760000*12*blocks)))
        ordered = sorted(values[1:])
        ends = []
        for q in (0.0025, 0.9975):
            location = q*(draws-1)
            i = int(location)
            end = ordered[i] + (location-i)*(ordered[min(i+1, draws-1)]-ordered[i])
            ends.append(end)
        result[key] = dict(pp=values[0], adjusted=ends, other="not inspected")
    return result


class TargetingVerificationTest(TestCase):
    def test_crossed_draws_against_cyclic_control_and_fresh_seed(self):
        for blocks, seed, draws in ((3, 221, 47), (1, 901, 1), (10, 778, 11)):
            rows, cells = panel(blocks, seed)
            scores = literal(cells, blocks, draws)
            snapshot = deepcopy((rows, scores))
            result = check.verify(rows, scores, draws=draws)
            self.assertEqual(result["blocks"], blocks)
            self.assertEqual(result["contrasts"], 5)
            self.assertEqual(result["strata"], 12*blocks*8*4*2)
            self.assertLess(result["max_abs_error"], 1e-11)
            self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
            self.assertEqual(check.verify(rows[::-1], scores, draws), result)
            self.assertEqual((rows, scores), snapshot)

    def test_zero_cells_and_exact_interpolation(self):
        rows, _ = panel(1)
        for row in rows:
            for field in ("z", "saved", "withdrawn", "n", "helpful", "harmful", "positive", "negative"):
                row[field] = 0
        estimates = {k: dict(pp=0, adjusted=[0, 0]) for k in ("g1", "blind", "fixed", "mixed", "zero")}
        self.assertEqual(check.verify(rows, estimates, draws=3)["max_abs_error"], 0)
        for q in (1, 399):
            self.assertEqual(check._quantile(range(24000), q), Fraction(23999*q, 400))
            self.assertEqual(check._quantile(range(401), q), q)

    def test_tampered_summary_and_sign(self):
        rows, cells = panel()
        scores = literal(cells, 3, 31)
        for field in ("pp", "lower", "upper"):
            altered = deepcopy(scores)
            record = altered["fixed"]
            if field == "pp":
                record["pp"] += 1e-10
            elif field == "lower":
                record["adjusted"][0] -= 1e-10
            else:
                record["adjusted"][1] += 1e-10
            with self.assertRaisesRegex(ValueError, field):
                check.verify(rows, altered, 31)
        altered = deepcopy(rows)
        record = next(x for x in altered if x["judge"] == "g5" and x["saved"] != 0)
        record["saved"] *= -1
        with self.assertRaises(ValueError):
            check.verify(altered, scores, 31)

    def test_reject_incomplete_or_malformed_rows(self):
        rows, cells = panel(1)
        scores = literal(cells, 1, 1)
        for change in (lambda r: r.pop(), lambda r: r.__setitem__(1, r[0]),
                       lambda r: r[0].update(block=2), lambda r: r[0].update(path=1),
                       lambda r: r[0].update(judge="g6"), lambda r: r[0].update(donor="other"),
                       lambda r: r[0].update(stratum="middle"), lambda r: r[0].update(withdrawn=40),
                       lambda r: r[0].update(n=False), lambda r: r[0].pop("z")):
            altered = deepcopy(rows)
            change(altered)
            with self.assertRaises(ValueError):
                check.verify(altered, scores, 1)
        for count in (0, True, -1):
            with self.assertRaises(ValueError):
                check.verify(rows, scores, count)
        scores["zero"]["pp"] = float("nan")
        with self.assertRaises(ValueError):
            check.verify(rows, scores, 1)
        scores.pop("zero")
        with self.assertRaises(ValueError):
            check.verify(rows, scores, 1)
