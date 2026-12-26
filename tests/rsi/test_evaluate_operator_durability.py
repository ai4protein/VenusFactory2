"""Integer crossed resampling and terminal choice interventions."""
from copy import deepcopy
from random import Random
from unittest import TestCase

from scripts.evidence_lab import evaluate_operator_durability as study

stats=study.statistics


def sample(unit,n=52):
    rng=Random(247)
    data={}
    for k in ("aligned","shuffled","empty","all"):
        data[k]={str(p):[[rng.randrange(0,unit*100+1)/unit for _ in range(n)]
                         for _ in range(6)] for p in range(1,13)}
    for p in data["aligned"]:
        data["aligned"][p][0]=data["shuffled"][p][0][:]
    return data


class Durability(TestCase):
    def test_independent_sums(self):
        for unit in (16000,288000):
            rows=sample(unit)
            extra=None if unit==16000 else [[(i-6)*1000]*52 for i in range(12)]
            entry=study.one(rows,extra,draws=128)
            self.assertEqual(len(entry["contrasts"]),10 if unit==16000 else 13)
            for name,row in entry["contrasts"].items():
                self.assertEqual(row["positive"]+row["negative"]+row["zero"],128)
                self.assertLessEqual(row["adjusted"][0],row["adjusted"][1])
            if extra:
                self.assertAlmostEqual(entry["contrasts"]["without_reversal"]["pp"],-500/unit)
            for family in (stats.GAINS,stats.ALIGNMENT):
                def get(i):
                    return entry["contrasts"][family[i]]["pp"]
                self.assertAlmostEqual(get(4),sum(get(i) for i in range(4)))

    def test_boundaries(self):
        matrices={k:[[(-1)**j*3200000 for j in range(50)] for _ in range(12)]
                  for k in (*stats.GAINS,*stats.ALIGNMENT)}
        stats_by_name=stats.bootstrap(matrices,16000,100)
        study.independent.verify(matrices,16000,stats_by_name,100)
        matrices[stats.GAINS[0]][0][4]=3200001
        with self.assertRaises(ValueError):
            stats.bootstrap(matrices,16000,100)
        self.assertAlmostEqual(stats.quantile([0,1840],1,1),1)
        self.assertAlmostEqual(stats.quantile([0,1840],1839,1),1839)
        invalid=sample(16000)
        invalid["aligned"]["3"][2][2]=.0000001
        with self.assertRaises(ValueError):
            stats.contrasts(invalid)

    def test_joint_intervals(self):
        summary={k:dict(adjusted=[.001,.003]) for k in (*stats.GAINS,*stats.ALIGNMENT,*stats.DECISIONS)}
        self.assertTrue(all(stats.decisions(summary).values()))
        for k in summary:
            for invalid in ([0,.3],[.1,.1],[-.3,.5]):
                cases=deepcopy(summary)
                cases[k]["adjusted"]=invalid
                self.assertEqual(sum(stats.decisions(cases).values()),2)
