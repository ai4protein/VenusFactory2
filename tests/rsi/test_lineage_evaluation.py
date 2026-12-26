"""End-to-end synthetic checks of the lineage assessment, including unit conversions."""
import random
import unittest

from scripts.evidence_lab import (
    check_lineage_statistics as checks, lineage_rank as rank,
    lineage_statistics as stats, lineage_supervision as supervisor,
    lineage_trace as trace, run_lineage as run,
)


def make_group(seed):
    rnd=random.Random(seed)
    return [[[rnd.randrange(10001) for _ in range(16)] for _ in range(9)] for _ in range(6)]


def rules():
    baseline = run.INITIAL
    moving = dict(baseline,generate=[0,0,0,0,1,1,0,0],trial=[0]*7+[1],
                  review=[0]*8+[1],gate=[-3,80,-1])
    with_errors = dict(moving,trial=[0,0,0,1,1,-1,2,0],review=[0,0,0,0,1,0,0,1,0],
                       mass=[50,30,10,10],gate=[20,60,0])
    return [baseline,moving,with_errors]


def ledger():
    choices=rules()
    data={}
    for p in range(1,13):
        for i,arm in enumerate(run.ARMS):
            h=[]
            for g in range(5):
                parent=h[-1]["retained"] if g else run.INITIAL
                proposed=choices[(p+g+(i if g else 0))%3]
                h.append(dict(before=parent,proposal=proposed,retained=proposed))
            data[f"{p}-{arm}"]=h
    return {"histories":data}


def expanded():
    # Vary the 60 columns without generating source documents.
    r=random.Random(11)
    def vector():
        return [r.randrange(0,stats.RANK*100) for _ in range(60)]
    def paths():
        return {p:[vector() for _ in range(5)] for p in rank.PATHS}
    return dict(groups=60,credit={k:paths() for k in run.ARMS},
                offered={k:paths() for k in run.ARMS},common=paths(),
                variants={k:paths() for k in rank.VARIANTS},
                reference={k:vector() for k in ("history","first","leader","local","uniform")})


class RankTests(unittest.TestCase):
    def test_constant_score(self):
        g=[[[1234]*16 for _ in range(9)] for _ in range(6)]
        prior=[300]*16
        refs=rank.references(prior,[g])
        for value in refs.values():
            self.assertAlmostEqual(value[0]/stats.RANK,12.34)
        for rule in rules():
            series,_=rank.evaluate(rule,prior,[g],"standard")
            self.assertEqual(series,refs["uniform"])

    def test_reference_timing(self):
        g=[[[0]*16 for _ in range(9)] for _ in range(6)]
        g[0][0][1]=10000
        g[0][1][1]=9000
        g[0][2][0]=7000
        ref=rank.references([0]*16,[g])
        self.assertEqual(ref["first"][0],9000*400)
        self.assertEqual(ref["leader"][0],7000*400)
        self.assertEqual(ref["local"][0],9000*400)
        self.assertEqual(ref["history"][0],7000*400)
        self.assertEqual(ref["uniform"][0],16000*25)

    def test_match(self):
        group=make_group(32)
        r=rules()[1]
        x,c=rank.matched([r,r,r], [500]*16, [group])
        self.assertEqual(c,[0,0,0])
        self.assertEqual(x[0],x[2])
        v,_=rank.evaluate(r,[500]*16,[group],"standard")
        self.assertEqual(v,x[0])

    def test_full_state(self):
        data=rank.ranking([120]*16,[make_group(6)],ledger())
        self.assertEqual(len(rank.contrasts(data)),31)
        for k in data["changed"]:
            self.assertEqual(data["changed"][k][0],0)
        self.assertEqual(data["verified_distinct_programs"],3)
        for arm,h in data["credit"].items():
            self.assertEqual(h,data["offered"][arm])

    def test_scale(self):
        # With a constant one-point advantage, refusing twice costs one point.
        self.assertEqual(stats.SUPERVISOR,stats.RANK*4*176)
        data=expanded()
        for arm in run.ARMS:
            for p in rank.PATHS:
                for g in range(1,5):
                    data["credit"][arm][p][g-1]=[0]*60
                    data["offered"][arm][p][g]=[stats.RANK]*60
        result=supervisor.assess(data,ledger())
        self.assertTrue(all(v==stats.SUPERVISOR for row in result["regret"]["reject"].values() for v in row))
        self.assertTrue(all(v==0 for row in result["regret"]["fixed"].values() for v in row))
        self.assertFalse(result["support"]["eligible"])

    def test_supervisor(self):
        data=expanded()
        result=supervisor.assess(data,ledger())
        self.assertEqual(result["verified"],12*10*176*8)
        self.assertEqual(len(supervisor.contrasts(result)),11)
        self.assertEqual(result["unused"],0)
        self.assertTrue(all(len(s)==176 for s in result["choices"]["1"]))
        self.assertEqual(sum(v["n"] for b in result["support"]["branches"].values() for v in b.values()),1920)

    def test_shadow(self):
        a,b,c=[3]*16,[-1]*16,[-10]*16
        v=dict(proposal=rules()[1],before=rules()[0],error=None,gate=[0,0,0],
               action="W",scores=[dict(saving=x) for x in (a,b,c)])
        d=trace.shadow(v,"search",2)
        self.assertTrue(d["different_inheritance"])
        self.assertFalse(d["terminal_error"])
        self.assertGreater(d["saving_per_period"],0)
        self.assertAlmostEqual(2*d["saving_per_period"],d["saving_last"])
        self.assertGreater(d["regret"],0)


class Statistics(unittest.TestCase):
    def test_paired_intervals(self):
        r=random.Random(14)
        for unit,k,n in ((stats.RANK,31,60),(stats.SUPERVISOR,11,10)):
            d={str(i):[[r.randint(-200*unit,200*unit) for _ in range(n)] for _ in rank.PATHS]
               for i in range(k)}
            summary=stats.summarize(d,unit,draws=103)
            self.assertEqual(checks.verify(d,unit,summary,draws=103)["draw_hashes_verified"],k)
            for col,v in summary.items():
                paths=list(map(sum,d[col]))
                self.assertAlmostEqual(v["path_deletion"][0],(sum(paths)-max(paths))/(unit*11*n))
                self.assertEqual(sum(v[j] for j in ["tied","improved","worse"]),12)

    def test_zero_width(self):
        d={str(i):[[stats.RANK]*60 for _ in rank.PATHS] for i in range(31)}
        r=stats.summarize(d,stats.RANK,draws=5)
        self.assertEqual(r["1"]["adjusted"],[1,1])
        self.assertFalse(r["1"]["passes"])
        with self.assertRaises(ValueError):
            stats.summarize(d,stats.SUPERVISOR)


class IntegratedTests(unittest.TestCase):
    def test_independent_assessment(self):
        from scripts.evidence_lab import evaluate_lineage as ev
        from unittest.mock import patch

        def fast(columns,unit):
            summary=stats.summarize(columns,unit,draws=103)
            audit=checks.verify(columns,unit,summary,draws=103)
            return dict(estimates=summary,bootstrap_check=audit)

        with patch.object(ev,"compare_matrices",side_effect=fast):
            scores,judges,summary=ev.assess_year(
                [1234]*16,ledger(),[make_group(i) for i in range(61)])
        from scripts.evidence_lab import lineage_tables
        from collections import defaultdict
        tables=defaultdict(list)
        lineage_tables.annual(tables,"mock",scores,judges,summary)
        self.assertEqual(len(tables["contrasts"]),42)
        self.assertEqual(len(tables["trajectories"]),240)
        for rows in tables.values():
            self.assertEqual(lineage_tables.encode(rows).count(b"\n"),len(rows)+1)
        for base,comparison in [("fixed","supervisor_fixed"),("g1","supervisor_1_5")]:
            contribution=sum(row["contribution_pp"] for row in tables["transitions"]
                             if row["reference"]==base)
            self.assertAlmostEqual(contribution,summary["supervision"]["estimates"][comparison]["pp"])
        self.assertEqual(judges["unused"],1)
        self.assertEqual(summary["independent"]["offers_per_path"],176)
        self.assertEqual(summary["variants"]["variant_cells"],240*61)
        self.assertEqual(len(summary["order"]),6)
        self.assertFalse(all(summary["criteria"].values()))
        self.assertEqual(len(scores["static"]),16)
        for key in ["fixed","g1"]:
            paired=[v for d in judges["paired"][key].values() for v in d.values()]
            self.assertEqual(sum(v.get("n",0) for v in paired),176*12*10)
            self.assertEqual(sum(v.get("terminal_corrected",0) for v in paired),
                             judges["actions"][key]["terminal_error"]-
                             judges["actions"]["g5"]["terminal_error"])
        for branch in "RAW":
            self.assertEqual(judges["changed_judges"]["fixed"][branch]["paths"],[])
            n=judges["actions"]["g5"].get("changed_"+branch,0)
            self.assertEqual(n>0,judges["changed_judges"]["g5"][branch]["rules"]>0)
        for row in scores["actions"]["adaptive"]["1"]:
            for k in ("leader","immediate"):
                self.assertEqual(sum(row["total"][k+"_"+v] for v in ("better","tied","worse")),61*18)

    def test_closed(self):
        from scripts.evidence_lab import evaluate_lineage as ev
        from unittest.mock import patch
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp, patch.object(ev,"BASE",Path(tmp)):
            ev.quiet()
            (ev.BASE/"2021_supervisor.json").touch()
            with self.assertRaises(ValueError):
                ev.quiet()
            with self.assertRaises(ValueError):
                ev.evaluate(opening=tmp,verify_source=tmp)


if __name__=="__main__":
    unittest.main()
