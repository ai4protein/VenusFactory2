"""Numerical oracles for the signed paired effects and decision criteria."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import contrasts as c
from rounds import G0, ARMS
import trial


def fake_path():
    def episode(g):
        menu = dict(action="adopt", allow_a=True, allow_r=True, selected=4+g,
                    hold=5, adopt=4+g, revert=3, bad_adopt=int(g==0), missed=0,
                    bad_revert=0, regret=int(g==0), no_return=4+g)
        return dict(yield_hits=g+4, updater=4+(g>0), origin=4+(g>0)*2, support=11-g,
                    unordered=3, both=4+g, actual=menu, gate=menu,
                    delayed=dict(gain=1, hits=4, ablated_hits=3, w_gain=0, f_gain=0,
                                 e_gain=1, e_harm_gain=1, e_other_gain=0, w_harm_gain=0,
                                 w_other_gain=0, f_harm_gain=0, f_other_gain=0, s2_hold=0, s2_revert=0, s2_adopt=1))
    linked = [episode(g) for g in range(5)]
    path = dict(linked=linked, mix=[[i+4,i+5]*4 for i in range(4)],
                shuffled=[linked[0]]*5, blind=[linked[0]]*5,
                live=dict(original=6, uniform=5, law=1, jitter=1, changed=2))
    base = dict(prior="hold", flips=2, support=11, fixed=[4]*9)
    return base, path


class Tests(unittest.TestCase):
    def test_signs_units(self):
        base, path = fake_path()
        m = c.metrics(base, path)
        self.assertEqual(m["g4.interaction"], (1,4))
        self.assertEqual(m["g4.updater_over.shuffled"], (1,4))
        self.assertEqual(m["g4.over.blind"], (4,4))
        self.assertEqual(m["g4.actual.reduction.bad_adopt"], (1,4))
        self.assertEqual(m["g4.combined_delta"], (0,14))
        self.assertEqual(m["g4.history_combined_delta"], (-2,14))
        self.assertEqual(m["g4.both_delta"], (4,4))
        self.assertEqual(m["g4.order_step"], (0,4))

    def test_action_denominators(self):
        menu = fake_path()[1]["linked"][0]["gate"]
        r = dict(menu, action="revert", revert=8)
        held = dict(menu, action="hold", missed=1, allow_r=False, revert=5, adopt=6)
        m = c.actions([(0, menu), (1, r), (1, r), (2, held)])
        self.assertEqual(m["revert"]["eligible"],3)
        self.assertEqual(m["revert"]["good"],2)
        self.assertEqual(m["revert"]["episodes"]["good"],1)
        self.assertEqual(m["hold"]["bad"],1)
        self.assertEqual(m["adopt"]["bad"],1)

    def test_claims(self):
        common, path = fake_path()
        metrics = {k:{"lo":0.01} for k in c.metrics(common, path)}
        menus = {label:[{k:dict(n=1, good=1) for k in c.ACTIONS} for _ in range(5)]
                 for label in c.MENUS}
        usage = dict(all=dict(valid=36, requests=36))
        ok, reqs, failed = c.decisions(metrics, menus, usage)
        self.assertTrue(all(ok.values()))
        for field, keys in reqs.items():
            for key in keys:
                metrics[key]["lo"] = 0
                ok, _, failed = c.decisions(metrics, menus, usage)
                self.assertFalse(ok[field] or ok["joint"])
                self.assertEqual(failed[field],[key])
                metrics[key]["lo"] = 0.01
        menus["gate"][4]["revert"]["good"] = 0
        usage["all"]["valid"] = 35
        ok, _, _ = c.decisions(metrics, menus, usage)
        self.assertFalse(ok["timing"] or ok["delivery"] or ok["joint"])

    def test_whole_blocks(self):
        # Only one block contributes. Leave it out and the effect vanishes.
        totals = [[0,0,0] for _ in range(32)]
        totals[6] = [32,32,32]
        score = c.intervals(dict(hit=(totals,4)))["hit"]
        self.assertEqual(score["lo"],0)
        self.assertEqual(score["hi"],3/32)
        self.assertEqual(score["mean"],1/32)
        self.assertEqual(score["lines"], [1/32]*3)
        self.assertEqual(score["leave"],[0,1/31])

    def test_combining(self):
        common, path = fake_path()
        rep = dict(common=common, paths={str(i):path for i in range(3)})
        episodes = [[rep]*8 for _ in range(32)]
        with patch.object(c, "draws", return_value=[]):
            results = c.summarize(episodes, dict(all=dict(valid=36, requests=36)))
        self.assertEqual(results["menus"]["gate"][0]["adopt"]["bad"], 768)
        self.assertEqual(results["initial"]["flips"],512)
        self.assertEqual(results["delayed"][4]["gain"],768)
        self.assertEqual(results["delayed_involved"][4]["gain"],32)
        self.assertEqual(results["estimates"]["g4.combined_delta"]["mean"],0)
        self.assertFalse(results["passed"]["joint"])

    def test_runnable(self):
        groups = [[[(5*i+j)%8 for j in range(6)] + [(i+j)%2] for i in range(8)]
                  for j in range(14)]
        paths = [dict(line=line,arm=arm,programs=[G0.export()]*5)
                 for line in range(3) for arm in ARMS]
        trial.prepare(paths)
        with self.assertRaises(ValueError):
            trial.prepare(paths+paths[:1])
        broken = deepcopy(groups)
        broken[-1][0][6] = True
        with self.assertRaises(ValueError):
            trial.target_reader(broken[-4:])
        rep = trial.evaluate_episode(1, groups[:10], groups[-4:], paths)[0]
        row = c.metrics(rep["common"], rep["paths"]["0"])
        self.assertEqual(row["g4.gate.delta"], (0,4))
        self.assertEqual(row["g4.delayed_gain"],(0,4))
