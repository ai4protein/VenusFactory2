"""Integration tests using artificial publication calendars only."""
from datetime import date,timedelta
from fractions import Fraction as Q
import json
import unittest

import gate
import lag_estimates
import lag_panel
import lag_transfer
import loop
from reader import wire


def artificial():
    rows = []
    for i in range(365):
        for j in range(3):
            start = date(2022,1,1)+timedelta(days=i)
            late = (i%19+j*4)%9>3
            after = start+timedelta(days=8 if late else 6)
            rows.append(dict(number=str(3*i+j+1),date=str(start),venue="v"+str(j),
                             indexed=str(after)))
    return rows


def sample():
    return dict(stopped=False,paths={f"{s}-{k}":dict(path=[dict(installed=p)
        for p in (gate.FIXED,gate.START,gate.FIXED,gate.START,gate.FIXED)])
        for s in loop.SEQS for k in loop.ARMS})


class Calendar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = artificial()
        cls.panels,cls.info = lag_panel.allocate(cls.rows,{})
        cls.bank = lag_panel.build(cls.rows,cls.panels,cls.info)
        cls.report = lag_transfer.rollout(cls.bank,sample())

    def test_no_lookahead(self):
        rows = [dict(r) for r in self.rows]
        ids = set(self.panels[0][-1])
        for r in rows:
            if r["number"] in ids:
                r["indexed"] = str(date.fromisoformat(r["date"])+timedelta(days=40))
        plan = lag_panel.allocate(rows,{})
        self.assertEqual(plan,(self.panels,self.info))
        changed = lag_panel.build(rows,*plan)
        a,b = [x["panels"][0]["windows"] for x in (self.bank,changed)]
        self.assertEqual(a[:-1],b[:-1])
        self.assertEqual(a[-1]["distances"],b[-1]["distances"])
        self.assertNotEqual(a[-1]["errors"],b[-1]["errors"])

    def test_threshold(self):
        base = dict(venue="v",date="2022-02-01",indexed="2022-02-08")
        self.assertEqual(lag_panel.outcome(base)[0][-1],0)
        self.assertEqual(lag_panel.outcome(dict(base,indexed="2022-02-09"))[0][-1],1)
        self.assertEqual(lag_panel.outcome(dict(base,indexed="2022-01-31"))[1],-1)

    def test_full_pipeline(self):
        stats = lag_estimates.summarize(self.report)
        self.assertFalse(stats["enough_panels"])
        self.assertFalse(stats["encouraging"])
        self.assertEqual(stats["scored"],8*8*3)
        v = stats["estimates"]["value"]
        self.assertEqual(Q(v["differences"]["1-3-full"]),0)
        self.assertEqual(v["scores"]["linked0"]["full"],v["comparators"]["gates-initial"])
        self.assertEqual(v["scores"]["linked3"]["full"],v["comparators"]["gates-fixed"])
        # Calendar windows are equally large within each panel. The panels have
        # different numbers of journals, so a paper and a panel carry different weights.
        totals = [r["denominator"] for r in self.report["panels"]]
        self.assertEqual(totals,[128,64])
        rows = [r["gates"]["initial"] for r in self.report["panels"]]
        self.assertTrue(all(r["weighted"]==r["value"] for r in rows))
        a,b = (Q(r["value"]) for r in rows)
        self.assertNotEqual(a,b)
        self.assertEqual(Q(v["comparators"]["gates-initial"]),(a+b)/2)
        values = stats["estimates"]["weighted"]
        self.assertEqual(Q(values["comparators"]["gates-initial"]),(2*a+b)/3)
        self.assertEqual(stats,lag_estimates.summarize(json.loads(wire(self.report))))

    def test_trial_retention(self):
        test = gate.batch
        wave = ((Q(2),Q(0),Q(1),Q(-2)),)*4
        self.assertEqual(lag_transfer.masks(test(gate.START,(),wave)),(15,15))
        for name,pair in (("withdraw",(15,0)),("refuse",(0,0))):
            rule = lag_transfer.RULES[name]
            self.assertEqual(lag_transfer.masks(test(rule,(),wave)),pair)

    def test_equal_groups_not_documents(self):
        second = json.loads(wire(self.report["panels"][0]))
        first = self.report["panels"][0]
        second["denominator"] = 3*first["denominator"]
        second["forecasts"]["q"] = dict(value="4",weighted="4")
        data = dict(panels=[first,second],paths=self.report["paths"])
        res = lag_estimates.summarize(data)
        self.assertEqual(res["estimates"]["value"]["comparators"]["forecasts-q"],"2")
        self.assertEqual(res["estimates"]["weighted"]["comparators"]["forecasts-q"],"3")
        self.assertFalse(res["deletion"]["robust"])
