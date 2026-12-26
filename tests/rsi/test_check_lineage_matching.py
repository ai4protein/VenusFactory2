"""Synthetic independent checks of common admission and withdrawal accounting."""
from copy import deepcopy
from fractions import Fraction
from random import Random
from unittest import TestCase

from scripts.evidence_lab import check_lineage_matching as check


ARMS = ("mixed", "blind", "adaptive", "fixed")
JUDGES = ("g1", "g2", "g3", "g4", "g5", "blind", "mixed", "fixed")
PATHS = [str(j) for j in range(1, 13)]


def fixture(n=8):
    base = {k: {p: [[2_000_000]*n for _ in range(5)] for p in PATHS} for k in ARMS}
    rules = [[100, 100, 100], [50, 0, 100], [-100, 50, 0], [0, 100, 0], [0, 0, 0]]
    histories = {}
    for p in PATHS:
        for arm in ARMS:
            programs = rules if arm == "adaptive" else [[-100, 100, -50]]*5
            histories[p+"-"+arm] = [dict(retained=dict(gate=g[:])) for g in programs]
    return dict(credit=base, offered=deepcopy(base), groups=n, unit=1_440_000), dict(histories=histories)


def blank(blocks):
    return [dict(block=b, judge=j, donor=d, path=p, stratum=s, n=0, withdrawn=0, z=0,
                 saved=0, helpful=0, harmful=0, positive=0, negative=0)
            for p in PATHS for b in range(1, blocks+1) for j in JUDGES for d in ARMS
            for s in ("low", "high")]


def reference(scores, ledger):
    def moments(pair):
        avg = Fraction(sum(pair), 2)
        return avg, sum(abs(x-avg) for x in pair)/2

    result = blank(scores["groups"]//6)
    for row in result:
        p, judge, arm = row["path"], row["judge"], row["donor"]
        if judge == "fixed":
            w, v = 50, 0
        else:
            a, g = ("adaptive", int(judge[1])-1) if judge.startswith("g") else (judge, 4)
            _, w, v = ledger["histories"][p+"-"+a][g]["retained"]["gate"]
        offset = (row["block"]-1)*6
        for other in set(PATHS)-{p}:
            for j in (1, 2, 3, 4):
                values = [scores["offered"][arm][other][j][i]-scores["credit"][arm][other][j-1][i]
                          for i in range(offset, offset+6)]
                x, dx = moments(values[:2])
                y, dy = moments(values[2:4])
                if x <= 0 or ("high" if x > 400_000 else "low") != row["stratum"]:
                    continue
                z = sum(values[4:])
                row["n"] += 1
                row["z"] += z
                row["positive"] += z > 0
                row["negative"] += z < 0
                if w*x + (100-w)*y > Fraction(v, 100)*(w*dx + (100-w)*dy):
                    continue
                row["withdrawn"] += 1
                row["saved"] -= z
                row["helpful"] += z < 0
                row["harmful"] += z > 0
    return result


class MatchingTest(TestCase):
    def test_hand_checked_boundary_and_self_exclusion(self):
        scores, ledger = fixture()
        # Only source 10, adaptive G2. The tail is intentionally incomplete.
        gains = (800000, 0, -400000, -400000, -101, 100, 1, 2)
        scores["offered"]["adaptive"]["10"][1] = [2000000+d for d in gains]
        rows = blank(1)
        for row in rows:
            if row["path"] == "10" or row["donor"] != "adaptive" or row["stratum"] != "low":
                continue
            row.update(n=1, negative=1, z=-1)
            # g1 is exactly on its MAD boundary. The fixed gate sees x+y=0.
            if row["judge"] in ("g1", "g2", "g3", "g5", "fixed"):
                row.update(withdrawn=1, helpful=1, saved=1)
        result = check.verify(scores, ledger, rows[::-1])
        self.assertEqual(result["eligible_trials"], 11)
        self.assertEqual(result["checked_decisions"], 88)
        self.assertEqual((result["blocks"], result["rows"]), (1, 768))
        scores["offered"]["adaptive"]["10"][1][1] += 1
        with self.assertRaisesRegex(ValueError, "Mismatch"):
            check.verify(scores, ledger, rows)

    def test_all_offers_and_u_irrelevance(self):
        scores, ledger = fixture(6)
        for arm in ARMS:
            for p in PATHS:
                for g in range(1, 5):
                    scores["offered"][arm][p][g][0] += 1
        rows = blank(1)
        for row in rows:
            if row["stratum"] == "low":
                row["n"] = 44
                if row["judge"] in ("g1", "g2", "g5"):
                    row["withdrawn"] = 44
        result = check.verify(scores, ledger, rows)
        self.assertEqual(result["eligible_trials"], 12*176)
        for path in ledger["histories"].values():
            for event in path:
                event["retained"]["gate"][0] = -100
        self.assertEqual(check.verify(scores, ledger, rows), result)

    def test_fractional_oracle_mixed_signs(self):
        rng = Random(427)
        scores, ledger = fixture(13)
        for key in ("credit", "offered"):
            for cohort in scores[key].values():
                for path in cohort.values():
                    for v in path:
                        v[:] = [rng.randrange(1000000, 3000000) for _ in v]
        for path in ledger["histories"].values():
            for entry in path:
                entry["retained"]["gate"] = [rng.randrange(-100, 101), rng.randrange(101),
                                             rng.randrange(-100, 101)]
        rows = reference(scores, ledger)
        rng.shuffle(rows)
        before = deepcopy((scores, ledger, rows))
        result = check.verify(scores, ledger, rows)
        self.assertEqual(result["checked_decisions"], sum(r["n"] for r in rows))
        self.assertEqual((scores, ledger, rows), before)
        self.assertGreater(sum(r["helpful"] for r in rows), 0)
        self.assertGreater(sum(r["harmful"] for r in rows), 0)

    def test_incomplete_duplicate_or_corrupted_rows(self):
        scores, ledger = fixture()
        rows = blank(1)
        for altered in (rows[1:], rows+[rows[0]], [dict(rows[0], block=True)]+rows[1:],
                        [dict(rows[0], n=0.0)]+rows[1:], [dict(rows[0], extra=0)]+rows[1:]):
            with self.assertRaises(ValueError):
                check.verify(scores, ledger, altered)
        for name in ("n", "withdrawn", "positive", "negative", "z", "saved", "helpful", "harmful"):
            with self.assertRaisesRegex(ValueError, name):
                check.verify(scores, ledger, [dict(rows[0], **{name: 1})]+rows[1:])
        for field in ("path", "block", "judge", "donor", "stratum"):
            with self.assertRaises(ValueError):
                check.verify(scores, ledger, [dict(rows[0], **{field: None})]+rows[1:])
        scores["credit"]["fixed"]["1"][0][0] = False
        with self.assertRaises(ValueError):
            check.verify(scores, ledger, rows)
