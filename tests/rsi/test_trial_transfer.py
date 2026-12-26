"""Synthetic loss ledgers for the independent trial transfer analysis."""
from copy import deepcopy
from fractions import Fraction
from itertools import permutations
import json
import unittest

from scripts.evidence_lab import trial_transfer as transfer


ZERO = dict(gate=0, carry=50, cuts=[0]*9)
ALL = dict(gate=-10001, carry=50, cuts=[-10001]*9)
KEEP = dict(gate=10000, carry=50, cuts=[0]*9)
MODELS = ("record", "shuffled", "state")


def histories():
    paths = {}
    for c in range(1, 7):
        for arm in MODELS+("empirical",):
            path = []
            for g in range(1, 6):
                slot = None if arm == "empirical" else f"g{g}-c{c}-"+("shared" if g == 1 else arm)
                path.append(dict(slot=slot, before=ZERO, proposal=ZERO, after=ZERO, error=None))
            paths[f"{c}-{arm}"] = path
    return deepcopy(paths)


def group(i, deltas, columns=15):
    review = [[5000]+[5000+d]*columns+[5000]*(15-columns) for d in deltas]
    return dict(topic=i, reviews=[deepcopy(review) for _ in range(6)])


def literal(rule, x, y, z):
    """Recompute one decision without calling the production gate."""
    index = 3*(1+int(x > 0)-int(x < 0)) + 1+int(y > 0)-int(y < 0)
    trial = x > rule["gate"]
    value = rule["carry"]*x+(100-rule["carry"])*y
    accept = trial and value > 100*rule["cuts"][index]
    return max(0, y)-trial*y+max(0, z)-accept*z


def literal_period(rule, pools):
    return sum(literal(rule, *signals) for i in range(1, 16)
               for signals in permutations(p[i]-p[0] for p in pools))


class TrialTransfer(unittest.TestCase):
    def test_other_paths_physical_slots_failure_and_equal_denominators(self):
        paths = histories()
        for arm in MODELS:
            paths[f"1-{arm}"][0]["proposal"] = ALL
        for arm in ("record", "state"):
            paths[f"1-{arm}"][1]["proposal"] = ALL
        paths["2-record"][2].update(proposal=None, error="timeout")
        paths["2-empirical"][3]["proposal"] = ALL
        data = [group(1, [-100, 100, 100]*3), group(2, [-100]*9), group(3, [0]*9)]
        original = deepcopy((paths, data))
        result = transfer.analyse(paths, data)
        self.assertEqual(original, (paths, data))
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        self.assertEqual(len(result["primary"]), 42)
        self.assertEqual(result["primary"]["1-keep"], [[0]*3]*6)
        self.assertEqual(result["primary"]["1-trial_all"], [[0]*3]*6)
        for c in range(2, 7):
            # The three G1 copies are one request. Two later identical proposals
            # count separately. The empirical row contributes no physical slot.
            self.assertEqual(result["primary"][f"{c}-keep"][5], [1.5/65, 0, 0])
            self.assertEqual(result["primary"][f"{c}-trial_all"][5], [0, 3/65, 0])
        self.assertEqual(result["direct"]["1-zero"][0], [5/6, 0, 0])
        self.assertEqual(result["direct"]["2-trial_all"][5], [1/3, 1, 0])
        support = result["support"]
        self.assertEqual([support[x] for x in ("positive", "negative", "all_tie")], [1, 1, 1])
        self.assertEqual([support["min_positive"], support["min_negative"]], [0, 0])
        self.assertEqual(support["by_chain"]["1"], dict(positive=0, negative=0, all_tie=3))
        self.assertEqual(support["by_chain"]["5"], dict(positive=1, negative=1, all_tie=1))
        comp = result["components"]
        self.assertEqual(comp["keep"][5]["counts"]["false_reject"], 5*3*6*6)
        self.assertEqual(comp["trial_all"][5]["counts"]["false_accept"], 5*3*6*6)
        for a, series in comp.items():
            for g, detail in enumerate(series):
                self.assertEqual(detail["opportunities"], 6*3*6*65*6)
                self.assertAlmostEqual(detail["loss_pp"], sum(detail["costs_pp"].values()))
                self.assertAlmostEqual(detail["loss_pp"],
                                       result["statistics"]["arms"][a]["primary"]["trajectory"][g])

    def test_round_after_subtraction_in_each_inner_period(self):
        paths = histories()
        paths["1-record"][4]["proposal"] = ALL
        # Only one of the 15 challengers differs from the reference.
        # The parent minus child numerator differences are +90, -90, +270
        # for the first topic, and -90, +90, -270 for the second.
        data = [group(1, [-60, 1, 29, -60, -26, 27, -60, 40, 50], 1),
                group(2, [-60, -26, 27, -60, 1, 29, -60, -50, 15], 1)]
        result = transfer.analyse(paths, data)
        # Half a bp rounds to zero and 1.5 rounds to two. Only one of
        # 65 slots changes and each period occupies each role twice.
        self.assertEqual(result["primary"]["2-keep"][2], [2/(100*3*65), 0])
        self.assertEqual(result["primary"]["2-trial_all"][2], [0, 2/(100*3*65)])

    def test_costs_include_both_periods_and_withdrawal_against_continuation(self):
        signals = {(-1, 20, 30): 2, (1, -5, -15): 1, (1, -9, 30): 3,
                   (2, 0, -8): 2, (1, 1, 0): 5, (0, 0, -1): 1}
        raw = transfer._audit(ZERO, signals)
        detail = transfer._components(raw)
        self.assertEqual(detail["opportunities"], 14)
        self.assertEqual(detail["counts"], dict(reject=3, provisional=11, withdraw=4,
                                                false_reject=2, reject_trial=2, reject_final=2,
                                                trial_harm=4, false_accept=2, false_rollback=3,
                                                withdraw_help=1, **{"continue": 7}))
        self.assertEqual(detail["losses_bp"], dict(reject_trial=40, reject_final=60,
                                                   trial_harm=32, false_accept=16, false_rollback=90))
        self.assertEqual(detail["withdraw_pp"], (15-90)/(200*14))
        self.assertEqual(detail["loss_pp"], 238/(200*14))

    def test_literal_mixed_queries_parents_and_proposals(self):
        paths = histories()
        for i, path in enumerate(paths.values()):
            before = ZERO
            for g, row in enumerate(path, 1):
                proposal = ZERO if g == 1 else dict(gate=i*7-90, carry=(i*g+4) % 101,
                                                    cuts=[i-g*j for j in range(9)])
                after = before if (i+g) % 3 == 0 else proposal
                row.update(before=before, proposal=proposal, after=after)
                before = after
        paths["3-shuffled"][4].update(proposal=None, error="missing",
                                     after=paths["3-shuffled"][4]["before"])
        data = [group(1, [0]*9), group(2, [0]*9)]
        for i, review in enumerate(data[0]["reviews"]):
            for j, pool in enumerate(review):
                pool[:] = [2000+(i*j+7*j*k+17*k+2*i*k) % 271 for k in range(16)]
        result = transfer.analyse(paths, data)
        judge = paths["5-state"][4]["after"]
        direct, primary = [], []
        for review in data[0]["reviews"]:
            periods = [review[i:i+3] for i in range(0, 9, 3)]
            direct.extend(literal_period(judge, pools) for pools in periods)
            seen = set()
            for key, path in paths.items():
                if key.startswith("5-"):
                    continue
                for row in path:
                    if not row["slot"] or row["slot"] in seen:
                        continue
                    seen.add(row["slot"])
                    parent, child = row["before"], row["proposal"] or row["before"]
                    gains = [round(Fraction(literal_period(parent, p)-literal_period(child, p), 180))
                             for p in periods]
                    primary.extend(literal(judge, *order) for order in permutations(gains))
            self.assertEqual(len(seen), 65)
        self.assertEqual(result["direct"]["5-state"][5], [sum(direct)/(200*90*18), 0])
        self.assertEqual(result["primary"]["5-state"][5], [sum(primary)/(200*len(primary)), 0])
        self.assertGreater(sum(primary), 0)

    def test_invalid_rows_and_histories(self):
        paths = histories()
        data = [group(1, [0]*9), group(2, [0]*9)]
        for rows in (None, data[:1], data[::-1], [data[0], data[0]], [None, None]):
            with self.assertRaises(ValueError):
                transfer.analyse(paths, rows)
        for depth in (0, 1, 2):
            wrong = deepcopy(data)
            item = wrong[0]["reviews"]
            for _ in range(depth):
                item = item[0]
            item.pop()
            with self.assertRaises(ValueError):
                transfer.analyse(paths, wrong)
        for bad in (-1, 10001, 1., True, "5", None):
            wrong = deepcopy(data)
            wrong[1]["reviews"][-1][-1][-1] = bad
            with self.assertRaises(ValueError):
                transfer.analyse(paths, wrong)
        for change in (dict(proposal=None), dict(error="failed"), dict(slot="g1-c2-record"),
                       dict(before=ALL), dict(after=KEEP), dict(proposal=ALL),
                       dict(proposal=dict(ZERO, carry=True)), dict(proposal=dict(ZERO, cuts=[]))):
            bad = deepcopy(paths)
            bad["2-state"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                transfer.analyse(bad, data)
        paths["6-empirical"][3]["slot"] = "g4-c6-empirical"
        with self.assertRaises(ValueError):
            transfer.analyse(paths, data)
