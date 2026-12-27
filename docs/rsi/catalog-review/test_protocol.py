"""Simulated end-to-end writer and review tests. Never contact Codex or Europe PMC."""
from copy import deepcopy
from random import Random
from unittest import TestCase

import audit
import campaign as c
import comparators
import metrics
import procedure as p
import sample as s
from access import pack, sha


def block(year, n=24):
    rng = Random(year)
    def row():
        return [rng.randrange(4) for _ in range(4)]
    return dict(year=year, calibration=[row() for _ in range(12)],
                rows=[row() for _ in range(n)], groups=list(range(n)))


def schedule(invalid=False):
    ledger, notes, opened, attempts = [], [], [], []
    blocks = [block(y) for y in s.YEARS[:-1]]
    def send(jobs):
        group = []
        for name,text,fields,decode in jobs:
            broken = invalid and (name=="writer-1-g0" or name.endswith("g2-reassigned"))
            proposal = p.CUMULATIVE if name.endswith("g0") else p.Rule(
                dict(entry=["add","under","avg"],keep=["sub","trial_delta","over"]))
            data = decode(dict(program=p.plain(proposal.to_data()),hypothesis="fixture",falsifier="fixture"))
            r = dict(case=name,rule=None if broken else data,request=sha(text.encode()),
                     receipt_digest="1"*64, requested="gpt-6.3-astra",effort="ultra",reconnections=0,
                     observed_model=False, observed_effort=False,
                     usage=dict(input_tokens=15,output_tokens=8,total_tokens=23,cached_input_tokens=0,
                                reasoning_output_tokens=2),status="invalid_expression" if broken else "valid")
            group.append(r)
            attempts.extend([dict(event="reserved",name=name,prompt_digest=r["request"],utc="1"),
                             dict(event=r["status"],name=name,digest=sha(pack(r)),utc="2")])
        ledger.extend(group)
        return group
    def note(event,**kw):
        notes.append(dict(event=event,**kw))
    def release(i):
        opened.append((i,len(ledger)))
        return blocks[i]
    series = c.run(release,send,note)
    return series,blocks,ledger,notes,opened,attempts


class Protocol(TestCase):
    def test_timing_and_reproduction(self):
        series,blocks,ledger,notes,opens,events = schedule()
        self.assertEqual(opens,[(0,3),(1,12),(2,12),(3,21),(4,21),(5,30)])
        self.assertEqual(len({r["case"] for r in ledger}),30)
        r = c.reconstruct(blocks,ledger,notes)
        self.assertEqual(c.projection(series),c.projection(r))
        self.assertEqual(audit.metering(ledger,events)["totals"]["total_tokens"],690)
        with self.assertRaises(ValueError):
            audit.metering(ledger,events[:-1])
        with self.assertRaises(ValueError):
            c.reconstruct(blocks,ledger[::-1],notes)
        with self.assertRaises(ValueError):
            c.reconstruct(blocks,ledger,notes[1:])

    def test_failed_slots(self):
        series,blocks,ledger,notes,opens,events = schedule(True)
        self.assertEqual(len(ledger),21)
        self.assertEqual(sum(r["rule"] is None for r in ledger),3)
        self.assertEqual(opens[-1],(5,21))
        self.assertEqual(audit.metering(ledger,events)["requests"],21)
        for arm in p.ARMS:
            self.assertEqual(series[1,arm].active,p.NEVER)
        self.assertEqual(c.projection(c.reconstruct(blocks,ledger,notes)),c.projection(series))

    def test_blinded_prompt_and_condition(self):
        example = block(2012)
        self.assertNotIn("Training rows",p.prompt(p.NEVER))
        self.assertNotEqual(p.examples(p.CUMULATIVE,example,True),p.examples(p.CUMULATIVE,example,False))
        changed = deepcopy(example)
        changed["rows"][0][-1] = (1+changed["rows"][0][-1])%4
        self.assertNotEqual(p.examples(p.CUMULATIVE,example,False),p.examples(p.CUMULATIVE,changed,False))
        with self.assertRaises(ValueError):
            c.validate(example,2013,24)
        with self.assertRaises(ValueError):
            p.case(1,"q",0,[0,1,True,3])
        with self.assertRaises(ValueError):
            p.decode(dict(program='{"entry":"trial_delta","keep":1}',hypothesis="x",falsifier="x"))

    def test_baseline_units(self):
        rows = block(2012)["rows"]
        fit = comparators.learn(rows)
        for row in rows:
            q = comparators.baselines(fit,row)
            base = q["quarter"]
            for key,rule in (("quarter",p.NEVER),("local",p.ALWAYS),("last",p.LATEST),("cumulative",p.CUMULATIVE)):
                x = p.panel(dict(block(2012),rows=[row]))
                v = p.votes(rule,x,cold=True)[0][0]
                self.assertEqual(base-q[key],p.returns(v,x.targets[0])[0])

    def test_contrasts(self):
        series, blocks, *_ = schedule()
        start = [p.CUMULATIVE]*3
        data = block(s.TEST,9)
        expected = metrics.analyse(series,start,data,blocks[0]["rows"],[0,1,2],reps=40)
        self.assertTrue(audit.verify_votes(series,start,data,expected))
        for name in ("reassigned","unaided","learn_reassigned","learn_unaided"):
            self.assertEqual(expected["intervals"][name], dict(effect=0,interval=[0,0]))
        self.assertFalse(expected["learning"])
        self.assertFalse(expected["transfer"])
        self.assertEqual(expected["disagreements"]["reassigned"][3]["action"],0)
        self.assertEqual([s["same_as_parent"] for s in expected["revisions"]["aligned"]][0],0)
        with self.assertRaises(ValueError):
            metrics.analyse(series,start,blocks[0],blocks[1]["rows"],[0,1,2],reps=40)

    def test_component_weighting(self):
        base = [21600,21600,-21600]
        result = metrics.infer(dict(a=base,b=[-i for i in base]),[0,0,2],reps=400)
        self.assertAlmostEqual(result["a"]["effect"],1000/3,7)
        self.assertEqual(result["a"]["interval"],[-1000,1000])
        self.assertEqual(result["a"]["effect"],-result["b"]["effect"])

    def test_meter_subset(self):
        _,_,rows,_,_,events = schedule(True)
        rows[0]["usage"]["cached_input_tokens"] = 22
        events[1]["digest"] = sha(pack(rows[0]))
        with self.assertRaises(ValueError):
            audit.metering(rows,events)
