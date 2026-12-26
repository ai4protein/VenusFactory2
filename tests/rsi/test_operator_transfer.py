from copy import deepcopy
from statistics import mean
from unittest import TestCase

from scripts.evidence_lab import operator_transfer as tr


def model(mask):
    return {k:[mask,100,1000,2,0,0] for k in tr.ACTIONS}


def sample():
    rows=[(25,0,1000,0),(35,1000,1000,-1000),(45,1000,-1000,1000),
          (-50,-1000,-1000,0),(-25,1000,0,1000),(-25,1000,-1000,-1000),
          (35,0,-1000,0),(-25,-2000,0,1000)]
    return rows*5,[rows*10,rows[::-1]*10,rows[1:]*11+rows[:3]]


def paths():
    return {key:[dict(retained=model(k),proposal=model(k)) for k in (0,1,1,0,1)]
            for key in tr.PATHS}


class TransferTest(TestCase):
    def test_permutation(self):
        examples=tr.policy.gains(sample()[0])
        altered=tr.permute(examples,"1")
        for k in tr.ACTIONS:
            self.assertEqual([r[:3] for r in examples[k]],[r[:3] for r in altered[k]])
            self.assertEqual(sorted(r[-1] for r in examples[k]),sorted(r[-1] for r in altered[k]))
        self.assertNotEqual(altered,examples)
        self.assertNotEqual(altered,tr.permute(examples,"2"))

    def test_actions_sum_and_error_support(self):
        feedback, groups=sample()
        info=tr.support(groups)
        costs,stats=tr.loss_matrix(paths(),feedback,groups)
        self.assertEqual(set(info["sign_groups"].values()),{3})
        for method in tr.METHODS:
            self.assertEqual(stats[method][0]["offers"],3*80*12)
            self.assertEqual(costs[method]["1"][0],costs[method]["12"][0])
        report=tr.analyse(costs,info)
        self.assertFalse(any(report["criteria"].values()))
        self.assertEqual(len(report["contrasts"]),12)
        self.assertGreater(report["contrasts"]["g1"]["pp"],0)
        self.assertEqual(report["contrasts"]["install"]["pp"],0)
        self.assertAlmostEqual(report["alignment"][-1],
                               sum(report["contrasts"][k]["pp"] for k in tr.ACTIONS))
        for k in tr.ACTIONS:
            self.assertEqual(stats[k][5]["offers"],stats["aligned"][5]["offers"])
        self.assertGreaterEqual(report["means"]["aligned"][5],info["perfect_switch_floor_pp"])

    def test_check_tampered_vectors(self):
        feedback,groups=sample()
        costs,_=tr.loss_matrix(paths(),feedback,groups)
        for method,g,v in (("shuffled",0,99),("reject",4,88),("none",3,42),("install",4,-1)):
            case=deepcopy(costs)
            row=case[method]["1"][g][:]
            row[0]=v
            case[method]["1"][g]=row
            with self.assertRaises(ValueError):
                tr.analyse(case,tr.support(groups))

    def test_latest_alternative_persists_after_failure(self):
        histories=paths()
        for path in histories.values():
            path[-1]["proposal"]=None
        costs,_=tr.loss_matrix(histories,*sample())
        for curve in costs["install"].values():
            self.assertEqual(curve[4],curve[5])

    def test_path_and_group_errors(self):
        rows=[[p+2*g for g in range(4)] for p in range(12)]
        value=tr.paired(rows)
        self.assertAlmostEqual(value["pp"],8.5)
        self.assertAlmostEqual(value["path_se"]**2,13/12)
        self.assertAlmostEqual(value["group_se"]**2,5/3)
        self.assertEqual(value["leave_path"][0],9)
        self.assertAlmostEqual(value["leave_group"][2],mean([v for row in rows for j,v in enumerate(row) if j!=2]))
