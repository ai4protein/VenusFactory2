"""Counterfactual checks on synthetic journals with known changes in loss."""
import json
import unittest

import numpy as np
import decisions as d
import supervision as sup
import trajectories as t
import evolution as e
from support import s, policies


def fixture():
    rng = np.random.default_rng(202733)
    counts = [1,2,1]*20
    stats = rng.integers(-10**6,10**6,(2,sum(counts),8,3,2))
    stats[...,1] = np.abs(stats[...,1])
    panel = dict(blocks=counts,statistics=dict(zip(e.PARENTS,stats.tolist())),
                 quarters=dict(zip(e.PARENTS,np.repeat(stats[:,:,:2],2,axis=2).tolist())),
                 parents=dict.fromkeys(e.PARENTS,np.full((sum(counts),6),200000000).tolist()))
    history = {}
    for p in t.PATHS:
        for idx,arm in enumerate(e.ARMS):
            parent = s.DEFAULT
            history[f"{p}-{arm}"] = line = []
            for g in t.ROUNDS:
                child = dict(edit=["mul",.5/(g+p*.3),"d"],trial="a" if g==1 else 1,
                             keep=(1 if (p+idx+g)%3 else 0))
                if g==3 and p==1:
                    child = None
                installed = (child or parent) if g!=4 else parent
                action = "initial" if g==1 else "failed" if not child else "R" if g==4 else "A"
                line.append(dict(parent=parent,child=child,installed=installed,action=action,
                                 differences=[0]*6))
                parent = installed
    return panel,dict(history=history)


class Transfer(unittest.TestCase):
    def test_actions_and_error_credit(self):
        g = (np.array([[[1,1,2,2,1,1],[1,1,2,2,-3,-3],[1,1,-1,-1,2,2],
                        [1,1,-1,-1,0,0]]],dtype=np.int64)*100000)
        old,new = np.asarray([[0,2,1,2]],dtype=np.int64),np.asarray([[2,1,2,0]],dtype=np.int64)
        report = d.summary(g,old,[1,1,2])
        self.assertEqual(report["decisions"]["A"]["negative_journals"],1)
        self.assertEqual(report["decisions"]["A"]["ties"],1)
        self.assertAlmostEqual(report["decision"],-1/3)
        self.assertAlmostEqual(report["withdrawal_contribution"],-1/6)
        self.assertAlmostEqual(report["no_withdrawal"],-1/6)
        brief = d.compare(g,old,new)
        for act in "RWA":
            self.assertEqual(brief["fixed_"+act].sum(),1)
            self.assertEqual(brief["new_"+act].sum(),0)
        np.testing.assert_equal(brief["gain"],[[1.5,1.5,1,.5]])
        rev = d.compare(g,new,old)
        np.testing.assert_equal(rev["introduced_loss"],brief["corrected_loss"])
        self.assertEqual(d.summary(g,new,[1,1,2])["decisions"]["A"]["positive_journals"],2)

    def test_cannot_help_by_hiding_failures(self):
        panel,ledger = fixture()
        self.assertEqual(t.programs(ledger,"real",3,"offered")[0], t.programs(ledger,"real",2,"installed")[0])
        changes,fail = sup.bank(panel,ledger)
        self.assertEqual(fail.sum(),1)
        self.assertTrue(np.all(changes[0,1]==0))
        gain,absent,spare = sup.challenge(changes,fail,2)
        self.assertEqual(gain.shape,(12,44,5,6))
        self.assertEqual(absent.sum(),11)
        self.assertFalse(absent[0].any())
        adjusted = changes.copy()
        adjusted[0,0]+=4000
        other = sup.challenge(adjusted,fail,2)[0]
        np.testing.assert_equal(gain[0],other[0])
        self.assertTrue((other[1:]!=gain[1:]).any())
        adjusted[0,1]=1
        with self.assertRaisesRegex(ValueError,"Failed proposal"):
            sup.challenge(adjusted,fail,2)
        _,report = sup.evaluate(changes,fail,ledger,2)
        for row in report["by_gate"].values():
            self.assertEqual(row["cases"],(12*44-11)*5)
            self.assertEqual(sum(k["total"] for k in row["decisions"].values()),row["cases"])
        self.assertEqual(sup.historical(ledger)["real"][3]["failed"],1)

    def test_external_vote_matches_development_implementation(self):
        panel,ledger = fixture()
        counts = panel["blocks"]
        rows = np.stack([t.source_rows(panel,k) for k in e.PARENTS])
        changes,fail = sup.bank(panel,ledger)
        gains,_,_ = sup.challenge(changes,fail,10)
        for i in range(4):
            candidate = ledger["history"]["1-real"][i+1]
            _,action,values = e.install(candidate["parent"],candidate["child"],(rows,counts))
            np.testing.assert_equal(gains[1,i,0],values)
        altered = gains.copy()
        altered[...,4:]*=-1
        bank = t.programs(ledger,"real",5,"installed")
        np.testing.assert_equal(d.judge(bank,altered),d.judge(bank,gains))

    def test_complementary_feedback_halves(self):
        panel,_ = fixture()
        full,(first,last) = t.budgets(panel,"adjusted")
        np.testing.assert_equal(first[:,:2],np.repeat(full[:,:1],2,axis=1))
        np.testing.assert_equal(last[:,:2],np.repeat(full[:,1:2],2,axis=1))
        self.assertFalse(np.array_equal(first,last))
        for short in (first,last):
            np.testing.assert_equal(short[:,2:],full[:,2:])

    def test_estimator_alignment(self):
        panel,ledger = fixture()
        # Only identical halves make both nested doses identical for every editor.
        for row,quarters in zip(panel["statistics"]["adjusted"],panel["quarters"]["adjusted"]):
            row[1] = row[0]
            quarters[:] = [row[0]]*4
        target = "adjusted"
        rows = t.source_rows(panel,target)
        n = panel["blocks"]
        fitted = policies(rows,n)
        base,curves = t.learning_curve(panel,"abc",target,rows,n,fitted)
        pairs,report = t.evaluate(panel,ledger,target,fitted,curves)
        self.assertTrue(all(z.shape==(12,60) for z in pairs.values()))
        self.assertAlmostEqual(report["parent"]["policy"],.2)
        for axis in t.AXES:
            np.testing.assert_allclose(pairs[axis+"/extra_feedback"],0,atol=1e-14)
            np.testing.assert_allclose(pairs[axis+"/G5-G1"],
                                       sum(pairs[f"{axis}/G{i}-G{i-1}"] for i in range(2,6)),atol=1e-14)
            for arm in ("regression","grid_deploy","grid_offer"):
                np.testing.assert_equal(curves[arm,5][axis][4],base[arm][axis])
        self.assertAlmostEqual(report["decisions"]["real/installed/G5"]["decision"],
                               report["trajectory"]["real/installed/G5"]["policy"]["mean"])
        json.dumps(report,allow_nan=False)


if __name__=="__main__":
    unittest.main()
