"""Synthetic checks for the crossed, paired admission analysis."""
import json
from statistics import mean, variance
import unittest

from agent.scientist.evidence_lab.feedback_attribution import INITIAL
from scripts.evidence_lab import score_attribution as study

KEEP = dict(INITIAL, gate=10000)
REVERT = dict(INITIAL, gate=-10001, cuts=[10000] * 9)
TAKE = dict(INITIAL, gate=-10001, cuts=[-10001] * 9)


def path(*rules):
    out = []
    old = INITIAL
    for new in rules:
        out.append(dict(before=old, proposal=new, after=new or old,
                        action="accept" if new else "failed", error=None if new else "timeout"))
        old = new or old
    return out


def fixture():
    paths = {(i, a): path(*([INITIAL]*4)) for a in study.ARMS for i in study.CHAINS}
    panel = [[(-1, 1, 300), (1, -1, 100), (1, 1, -200), (1, 0, 0)] for _ in range(6)]
    return paths, panel


class PairedTest(unittest.TestCase):
    def test_costs_action_choice_and_failed_upgrade(self):
        paths, panel = fixture()
        for i in study.CHAINS:
            paths[i, "truth"] = path(REVERT, KEEP, TAKE, None)
        result = study.score(paths, panel)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(result["panel"]["future"], dict(wins=12, losses=6, ties=6))
        g0, g1, g2, g3, g4 = result["arms"]["truth"]
        self.assertEqual(g0["costs_pp"], dict(false_accept=.5, false_reject=.75, false_rollback=.25))
        self.assertEqual(g0["regret_pp"], 1.5)
        self.assertEqual(g1["regret_pp"], 1.)
        self.assertEqual(g2["changed_actions"], 144)
        self.assertEqual(g2["changed_choices"], 0)
        self.assertEqual(g3["changed_choices"], 144)
        self.assertEqual(g3["paired"], dict(wins=72, losses=36, ties=36))
        self.assertEqual(g3["adjacent_gain_pp"], .5)
        self.assertEqual(g4["regret_pp"], .5)
        self.assertEqual(g4["changed_actions"], 0)
        self.assertEqual(result["controls"]["mean"]["actions"], dict(accept=12, reject=0, rollback=12))
        self.assertEqual(result["controls"]["keep"]["regret_pp"], 1.)
        self.assertEqual(result["controls"]["accept"]["regret_pp"], .5)
        self.assertEqual(result["contrasts"]["acceleration"]["pp"], 0.)
        self.assertEqual(result["contrasts"]["g1_to_g4"]["pp"], .5)
        for ref in ("initial", "empirical", "state", "sham"):
            self.assertEqual(result["contrasts"][ref]["adjusted"], [1., 1.])

    def test_omit_one_against_explicit_cross_product(self):
        paths, _ = fixture()
        c, k, p = range(6), range(8), range(3)
        outcomes = [[100*j, 300, -100] for j in k]
        panel = [[(0, 0, z) for z in values] for values in outcomes]
        for i in c:
            paths[i+1, "truth"] = path(KEEP, KEEP, KEEP, TAKE if i < 3 else KEEP)

        def value(chains=c, groups=k, proposals=p):
            return mean(outcomes[j][t] / 100 if i < 3 else 0
                        for i in chains for j in groups for t in proposals)

        contrasts = study.score(paths, panel)["contrasts"]
        ref = contrasts["sham"]
        self.assertEqual(ref["pp"], value())
        self.assertEqual(contrasts["acceleration"]["pp"], value())
        self.assertEqual(ref["by_chain"], [value([i]) for i in c])
        self.assertEqual(ref["leave_proposal_pp"], [value(proposals=set(p)-{t}) for t in p])
        for key, ids in (("chain", c), ("cluster", k)):
            one = [value([i]) if key == "chain" else value(groups=[i]) for i in ids]
            omitted = [value(set(c)-{i}) if key == "chain" else value(groups=set(k)-{i}) for i in ids]
            self.assertEqual(ref["leave_"+key], [min(omitted), max(omitted)])
            self.assertAlmostEqual(ref[key+"_se"]**2, variance(one)/len(ids))
        self.assertAlmostEqual(ref["se"]**2, ref["chain_se"]**2 + ref["cluster_se"]**2)
        low, high = ref["adjusted"]
        self.assertAlmostEqual((high-low) / (2*ref["se"]), 4.219309115883429)
        self.assertAlmostEqual((high+low)/2, value())

    def test_reject_incomplete_panels_and_inconsistent_states(self):
        paths, panel = fixture()
        for broken in (panel[:5], [g[:1] for g in panel], [*panel, panel[0][1:]],
                       [[(0, v, 1), (1, 0, 1)] for v in (0, 0, 0, 0, 0, True)],
                       [[(0, 0, -10001), (1, 1, 1)]]*6):
            with self.assertRaises(ValueError):
                study.score(paths, broken)
        for bad in (dict(after=KEEP), dict(before=KEEP), dict(action="failed"), dict(error="timeout")):
            paths, panel = fixture()
            paths[6, "state"][1].update(bad)
            with self.assertRaises(ValueError):
                study.score(paths, panel)
        paths, panel = fixture()
        paths.pop((6, "state"))
        with self.assertRaises(ValueError):
            study.score(paths, panel)
