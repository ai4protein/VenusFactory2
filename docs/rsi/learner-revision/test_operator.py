"""No external calls. Check staged outcomes, lock behavior and blocked deliveries."""
from fractions import Fraction as Q
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import operator_pilot as op
import operator_rules as core
from operator_pilot import rx,wire,digest


def answers(prompts, failed=(), error="invalid_program"):
    out = {}
    for key,prompt in prompts.items():
        bad = key in failed
        program = None if bad else dict(update="strong",entry="u",keep="u")
        out[key] = dict(prompt_sha256=digest(prompt),error=error if bad else None,
                        program=program,formula_digest=digest(wire(program)),
                        problems=[] if not bad or error=="invalid_program" else [error],
                        reconnections=0,https_retry=False,actual_model=None,
                        **{k:100 for k in rx.delivery.COUNTERS})
    return out


class Delivery(unittest.TestCase):
    def test_program(self):
        self.assertEqual(rx.parse(wire(core.START).decode()),core.START)
        for tree in (True,"u",[],["mul",2,"bad"],9,1e-7,["ifpos",1,0,"bad"]):
            with self.assertRaises(ValueError):
                rx.parse(wire(dict(core.START,update=tree)).decode())
        with self.assertRaises(ValueError):
            rx.parse('{"entry":1,"keep":0,"update":0,"update":2}')
        for name in ("keep","entry"):
            with self.assertRaises(ValueError):
                rx.parse(wire(dict(core.START,**{name:"w"})).decode())

    def test_schedule(self):
        waves = op.registration()["schedule"]
        self.assertEqual(len(waves),13)
        self.assertEqual(len({x for w in waves for x in w}),39)
        self.assertTrue(all(len(w)==3 for w in waves))

    def test_no_holes(self):
        meta = op.registration()
        with TemporaryDirectory() as root:
            folder = Path(root)
            (folder/"g1-s0-common.json").touch()
            with self.assertRaises(ValueError):
                op.check_reservations(folder,meta)
            for k in meta["schedule"][0]:
                (folder/(k+".json")).touch(exist_ok=True)
            op.check_reservations(folder,meta)
            (folder/"pending.pending").touch()
            with self.assertRaises(ValueError):
                op.check_reservations(folder,meta)

    def test_capture(self):
        total = op.totals(answers(dict(a="one",b="two"),["a"]))
        self.assertEqual(total["calls"],2)
        self.assertEqual(total["counters"]["input_tokens"],dict(known=200,unknown=0))
        self.assertEqual(total["failures"],{"invalid_program":1})
        j = answers(dict(a="test"))
        j["a"]["total_tokens"] = None
        self.assertEqual(op.totals(j)["counters"]["total_tokens"],dict(known=0,unknown=1))


class Program(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = core.build(range(8))

    def test_reference(self):
        archive = json.loads(op.f.read(op.HERE/"refits.json"))
        for key,formula in (("main","step"),("strong","strong"),("light","light")):
            trace = core.play(dict(core.START,update=formula),self.bank)
            for model in core.MODELS:
                for i,step in enumerate(trace["steps"][model]):
                    target = archive["models"][model]["groups"][i]["arms"][key]
                    self.assertEqual(step["weights"],target["weights"])
                    for offer,vote,reference in zip(step["offers"],step["votes"],
                                                    target["decisions"],strict=True):
                        self.assertEqual(Q(offer[0])+Q(offer[1]),Q(reference["a"]))
                        self.assertEqual(offer[2:],[reference["b"],reference["c"]])
                        self.assertEqual("R" if not vote[1] else "A" if vote[2] else "W",
                                         reference["action"])

    def test_only_source(self):
        t = self.bank["adjusted"][0]
        censored = core.Task(t.parent,t.signals,())
        for tree in ("step","mean",["mul",0.4,"low"],["sub","axis","w"]):
            self.assertEqual(core.revision(tree,t),core.revision(tree,censored))
        self.assertEqual(core.revision(0,t),t.parent)
        self.assertEqual(core.revision(8,t),(10**6,)*3)
        self.assertEqual(core.revision(-8,t),(-10**6,)*3)

    def test_paired(self):
        offers = tuple(tuple(map(Q,row)) for row in ((1,2,3,4),(1,3,4,5),(-3,0,1,2)))
        changed = core.shift(offers)
        self.assertEqual(core.shift(changed),offers)
        self.assertEqual([x[:2] for x in offers],[x[:2] for x in changed])
        self.assertCountEqual([x[2:] for x in offers],[x[2:] for x in changed])
        self.assertNotEqual(changed,offers)

    def test_reports(self):
        record = core.play(core.START,self.bank)
        self.assertEqual(core.comparison(record,record),(0,0,0,0))
        self.assertTrue(all(sum(row[2] for row in m)==24 for m in record["report"].values()))
        arms = [op.Sequence(1,k) for k in op.ARMS]
        self.assertEqual(len({x.prompt() for x in arms}),1)
        for x in arms:
            x.step("g1-s1-common",core.START,self.bank)
            self.assertEqual(x.action,"R")
            self.assertEqual(len(x.history),1)
        self.assertEqual(len({x.prompt() for x in arms}),3)
        self.assertEqual(arms[1].reports,[])
        self.assertTrue(arms[2].log[0]["report_changed"])

    def test_failure(self):
        seq = op.Sequence(0,"linked")
        seq.step("bad",None,self.bank)
        self.assertEqual((seq.action,seq.previous,seq.history,seq.program),("F",None,(),core.START))
        self.assertEqual(seq.reports,[])

    def test_terminate(self):
        with patch.object(core,"build",return_value=self.bank):
            all_failed = op.run(lambda p:answers(p,list(p)))
            violation = op.run(lambda p:answers(p,[next(iter(p))],"unexpected_tool"))
        for result in (all_failed,violation):
            self.assertTrue(result["stopped"])
            self.assertEqual(result["budget"]["calls"],3)
            self.assertTrue(all(not rows for rows in result["paths"].values()))

    def test_full_run(self):
        def supply(indices):
            self.assertEqual(tuple(indices),tuple(range(40)))
            return {k:v*5 for k,v in self.bank.items()}
        with patch.object(core,"build",side_effect=supply):
            result = op.run(lambda p:answers(p,["g2-s2-linked"]))
        self.assertFalse(result["stopped"])
        self.assertEqual(result["budget"]["calls"],39)
        self.assertEqual(result["budget"]["failures"],{"invalid_program":1})
        self.assertEqual(sum(len(path) for path in result["paths"].values()),45)
        self.assertEqual(result["paths"]["2-linked"][1]["action"],"F")
