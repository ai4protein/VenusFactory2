"""Synthetic checks for disjoint review and offer calibration folds."""
from copy import deepcopy
import json
from statistics import mean
import unittest

from scripts.evidence_lab import index_calibration as index


START = dict(gate=0, carry=50, cuts=[0]*9)
KEEP = dict(START, gate=10000)
TRIAL = dict(START, gate=-10001, cuts=[-10001]*9)
SEARCH = dict(seed=KEEP, axis=[-10000, 0]+[0]*9, window=4)
WITHDRAW = dict(seed=dict(START, gate=-10001), axis=[0, 10]+[0]*9, window=1)
POS = (-1000, 2000, 2000)


def group(i, values=POS, skip=0):
    return dict(topic=i, reviews=[[[5000]+[5000]*skip+[5000+x]*(15-skip) for x in values*3]
                                  for _ in range(6)])


def inputs():
    h, donors = {}, {}
    for c in range(1, 7):
        for arm in ("active", "frozen", "state", "empirical"):
            active = [SEARCH]*4+[WITHDRAW]
            retained = active if arm == "active" else [SEARCH if arm == "frozen" else None]*5
            h[f"{c}-{arm}"] = [dict(retained=generator, after=START) for generator in retained]
        for arm in ("record", "shuffled", "state", "empirical"):
            path = []
            for g in range(1, 6):
                name = None if arm == "empirical" else f"g{g}-c{c}-"+("shared" if g == 1 else arm)
                # Exactly one positive offer in fold one, one negative in fold
                # two. An empirical proposal is deliberately not a model slot.
                candidate = {"g1-c1-shared": TRIAL, "g1-c4-shared": KEEP,
                             None: TRIAL}.get(name, START)
                failed = name == "g2-c5-record"
                path.append(dict(slot=name, before=START, after=START,
                                 proposal=None if failed else candidate,
                                 error="timeout" if failed else None))
            donors[f"{c}-{arm}"] = path
    return h, donors, [group(i) for i in range(1, 61)]


class IndexCalibration(unittest.TestCase):
    def test_different_donor_fold_required_and_all_controls_present(self):
        h, d, rows = inputs()
        original = deepcopy((h, d, rows))
        out = index.analyse(h, d, rows)
        self.assertEqual(original, (h, d, rows))
        self.assertEqual(out, json.loads(json.dumps(out, allow_nan=False)))
        losses = out["losses"]
        self.assertEqual(set(losses), {
            "active_direct", "active_meta", "frozen_direct", "frozen_meta",
            "state_direct", "state_meta", "active_no_withdraw",
            "empirical_direct", "empirical_meta", "zero", "keep", "trial_all"})
        for method, paths in losses.items():
            self.assertEqual(set(paths), set("123456"))
            for path in paths.values():
                self.assertEqual([len(vector) for vector in path], [30]*6)
            for g, stage in enumerate(out["details"]["arms"][method]):
                self.assertEqual(stage["opportunities"], 6*4*30*1404)
                self.assertAlmostEqual(stage["loss_pp"], mean(x for v in paths.values() for x in v[g]))
                self.assertAlmostEqual(stage["loss_pp"], sum(stage["costs_pp"].values()))
        for c in "123456":
            # Each period gives +667 bp for TRIAL, -333 bp for KEEP. On
            # fold two SEARCH retains its KEEP seed. Its held-out fold one
            # therefore misses 667 bp once per 39. In-fold scoring gives zero.
            self.assertEqual(losses["active_meta"][c][1], [667/(200*39)]*30)
            self.assertEqual(losses["frozen_meta"][c][5], [667/(200*39)]*30)
            # On the direct POS panel SEARCH chooses gate -10000. The
            # negative offer is tried and then withdrawn on all assessments.
            self.assertEqual(losses["active_direct"][c][1], [333/(400*39)]*30)
            self.assertEqual(losses["zero"][c], [[0]*30]*6)
            self.assertEqual(losses["state_meta"][c], losses["zero"][c])
            self.assertEqual(losses["state_direct"][c], losses["zero"][c])
            self.assertEqual(losses["keep"][c], [[667/(200*39)]*30]*6)
            self.assertEqual(losses["trial_all"][c], [[333/(200*39)]*30]*6)
            self.assertEqual(losses["empirical_meta"][c], [[0]*30]*6)
        support = out["support"]
        self.assertEqual([support[k] for k in ("positive", "negative", "both", "all_tie")],
                         [60, 60, 60, 0])
        self.assertEqual(support["by_group"][0],
                         dict(topic=1, positive=True, negative=True, both=True, all_tie=False,
                              positive_count=36, negative_count=36, zero_count=2736))

    def test_matched_counts_action_costs_and_withdrawal_value(self):
        out = index.analyse(*inputs())
        direct, meta = (out["details"]["training"][k] for k in ("direct", "meta"))
        for scale in (direct, meta):
            self.assertEqual(scale["opportunities"], 4*30*1404)
            self.assertEqual(scale["signals"], 3*4*30*1404)
            for entry in scale["by_signal"].values():
                self.assertAlmostEqual(entry["mean_abs_bp"], scale["mean_abs_bp"])
                self.assertAlmostEqual(entry["nonzero_rate"], scale["nonzero_rate"])
        self.assertAlmostEqual(direct["mean_abs_bp"], 5000/3)
        self.assertEqual(direct["nonzero_rate"], 1)
        self.assertAlmostEqual(meta["mean_abs_bp"], 1000/78)
        self.assertAlmostEqual(meta["nonzero_rate"], 2/78)
        arms = out["details"]["arms"]
        for a, b in zip(arms["active_meta"], arms["active_no_withdraw"], strict=True):
            self.assertEqual(a["trial_rate"], b["trial_rate"])
            self.assertEqual(b["withdraw_rate"], 0)
            self.assertAlmostEqual(a["withdraw_pp"], b["loss_pp"]-a["loss_pp"])
        last = arms["active_meta"][-1]
        self.assertEqual(last["trial_rate"], 1)
        self.assertAlmostEqual(last["withdraw_rate"], 77/78)
        self.assertAlmostEqual(last["withdraw_pp"], 333/(400*39))
        self.assertEqual(last["costs_pp"]["false_accept"], 0)
        self.assertAlmostEqual(last["costs_pp"]["trial_harm"], last["loss_pp"])
        self.assertAlmostEqual(arms["keep"][1]["costs_pp"]["reject_final"], 667/(400*39))

    def test_first_thirteen_direct_but_fifteen_for_substitutions(self):
        _, donors, _ = inputs()
        rules, _, sources = index.trial._paths(donors)
        direct, folds = index._group(group(1, skip=13)["reviews"], rules, sources)
        self.assertEqual(direct, {(0, 0, 0): 1404})
        # Only the last two challengers differ. Their inner losses are still
        # averaged across all 15 before integer bp rounding and permutation.
        self.assertEqual(folds[0], {(0, 0, 0): 1368, (89, 89, 89): 36})
        self.assertEqual(folds[1], {(0, 0, 0): 1368, (-44, -44, -44): 36})

    def test_independent_review_group_and_unpaired_tail(self):
        h, d, rows = inputs()
        rows[0] = group(1, (0, 0, 0))
        rows.append(group(61, (-1000, -1000, -1000)))
        out = index.analyse(h, d, rows)
        self.assertEqual(out["support"]["groups"], 60)
        self.assertEqual(out["support"]["all_tie"], 1)
        self.assertEqual(out["support"]["omitted"], 1)
        # Calibrating on the all-tie group leaves SEARCH at KEEP. Testing
        # on POS costs 667 bp in one of the four directions. Using POS as
        # both calibration and test would instead charge a trial harm.
        first = out["losses"]["active_direct"]["1"][1]
        self.assertEqual(first[0], 667/(400*39))
        self.assertEqual(first[1], 333/(400*39))
        rows.pop()
        rows[0]["reviews"], rows[1]["reviews"] = rows[1]["reviews"], rows[0]["reviews"]
        self.assertEqual(index.analyse(h, d, rows)["losses"], out["losses"])

    def test_malformed_or_short_panels(self):
        h, d, rows = inputs()
        with self.assertRaisesRegex(ValueError, "30 pairs"):
            index.analyse(h, d, rows[:59])
        with self.assertRaises(ValueError):
            index.analyse(h, d, rows[::-1])
        bad = deepcopy(d)
        bad["3-state"][0].update(proposal=TRIAL)
        with self.assertRaises(ValueError):
            index.analyse(h, bad, rows)
        h["5-active"][1]["retained"] = dict(SEARCH, axis=[0]*11)
        with self.assertRaises(ValueError):
            index.analyse(h, d, rows)
