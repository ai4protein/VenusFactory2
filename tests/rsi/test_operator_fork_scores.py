"""Keep all scheduled forks in the endpoint and cluster packets by parent."""
from random import Random
from unittest import TestCase

from scripts.evidence_lab import operator_fork_scores as scoring

forks=scoring.forks


def inputs():
    rng=Random(905)
    def case():
        return (rng.choice([-50,0,50]),*(rng.choice([-1000,0,1000]) for _ in range(3)))
    def rule(bits):
        return {k:[bits,50,1000,2,20,1] for k in scoring.BRANCHES}
    data=dict(results={},parents={str(k):rule(1) for k in range(1,13)},usage={})
    for i in forks.PACKETS:
        for k,mask in zip(forks.ARMS,[0,1,7],strict=True):
            err="timeout" if k=="paired" and i<=13 else None
            slot=forks.name(i,k)
            data["results"][slot]=dict(packet=i,arm=k,parent=forks.parent(i),
                                       proposal=None if err else rule(mask),error=err)
            data["usage"][slot]=dict(error=err,seconds=1,total_tokens=None if err else 10)
    return data,[case() for _ in range(4000)],[[case() for _ in range(80)] for _ in range(200)]


class Contrast(TestCase):
    def test_location_and_dispersion(self):
        rows=[[i*16000+200,i*16000-200] for i in range(60)]
        s=scoring.dispersion(rows)
        self.assertEqual(s["by_parent"],list(range(24,36)))
        self.assertAlmostEqual(s["group_se"],.0125)
        self.assertAlmostEqual(s["parent_se"],(13/12)**.5)
        self.assertAlmostEqual(s["pp"],29.5)
        self.assertAlmostEqual(s["leave_parent"][-1],29)
        with self.assertRaises(ValueError):
            scoring.dispersion(rows[:-1])

    def test_randomization(self):
        self.assertEqual(scoring.permutation([0]*60)["p"],1)
        self.assertEqual(scoring.permutation([1]*60)["count"],0)
        with self.assertRaises(ValueError):
            scoring.permutation([1]*59)

    def test_denominators(self):
        data,adaptation,groups=inputs()
        outcomes,summary=scoring.evaluate(data,adaptation,groups,True)
        self.assertEqual(summary["delivery"]["paired"]["success"],47)
        self.assertEqual(summary["complete"],list(range(14,61)))
        self.assertFalse(summary["criteria"]["delivery"])
        self.assertFalse(summary["criteria"]["generation_benefit"])
        self.assertEqual(outcomes["mixed"],outcomes["parent"])
        for i in range(1,14):
            self.assertEqual(outcomes["paired"][str(i)],outcomes["parent"][str(i)])
        for k in scoring.CONTROLS:
            delta=summary["means"][k]-summary["means"]["paired"]
            self.assertAlmostEqual(delta,summary["contrasts"][k]["pp"])
            self.assertAlmostEqual(delta,sum(summary["contrasts"][k]["action_pp"].values()))
        data["results"]["p01-paired"]["parent"]="12"
        with self.assertRaises(ValueError):
            scoring.evaluate(data,adaptation,groups,True)
