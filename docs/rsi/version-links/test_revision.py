"""Causal isolation, accounting, failure carry-forward and delivered-slot controls."""
from fractions import Fraction as Q
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reader import digest
import exposure
import revision as r


TREE = {"entry":["sub","under","over"],"keep":["mul",0.25,"avg"]}


def responses(prompts,invalid=()):
    return {slot:dict(prompt_sha256=digest(text), program=None if slot in invalid else TREE,
                      error="timeout" if slot in invalid else None, problems=[],
                      **{key:None if slot in invalid else 10 for key in r.delivery.COUNTERS})
            for slot,text in prompts.items()}


class Revision(unittest.TestCase):
    def test_schedules(self):
        waves = r.schedule()
        self.assertEqual(len(waves),13)
        self.assertEqual(len(set(sum(waves,[]))),39)
        for group in waves[1:]:
            self.assertEqual({s[-len(s.split("-")[-1]):] for s in group},set(r.BRANCH))
            self.assertEqual({s.split("-")[1] for s in group},{"p0","p1","p2"})

    def test_partial_resume(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for key in r.schedule()[0]:
                (folder/(key+".json")).touch()
            r.check_existing(folder)
            (folder/(r.schedule()[1][2]+".json")).touch()
            with self.assertRaises(ValueError):
                r.check_existing(folder)

    def test_control_and_prompt_scope(self):
        prompts = {}
        def batch(x):
            prompts.update(x)
            return responses(x,{"r3-p1-reset"})
        result = r.run(r.data(),batch)
        self.assertEqual(result["budget"]["calls"],39)
        self.assertEqual(result["budget"]["totals"]["input_tokens"],dict(known=380,unknown=1))
        paths = result["paths"]
        self.assertEqual(paths["1-reset"][2]["installed"],TREE)
        for source in r.credit.ARMS:
            a,b,c = [paths["1-"+k][1]["groups"][source] for k in r.BRANCH]
            self.assertEqual(a,b)
            for truth,shuffled in zip(a,c,strict=True):
                if truth is not None:
                    for key in ("action","forced","gain","costs"):
                        self.assertEqual(truth[key],shuffled[key])
        for slot,question in prompts.items():
            payload = json.loads(question.splitlines()[-1])
            g = int(slot[1])
            self.assertEqual(len(payload["summaries"]),3*(g-1)+1)
            self.assertEqual(payload["starting_rule"],r.ZERO if g==1 or slot.endswith("reset") else TREE)
            self.assertEqual(max(row[0] for row in payload["summaries"]),g)

    def test_zero_rule_reproduces_original_decisions(self):
        offers = r.data()
        ledger = json.loads(r.credit.LEDGER.read_bytes())["lines"]
        for source in r.credit.ARMS:
            history = ()
            for g,group in enumerate(offers[source]):
                _,learn,rows = exposure.wave(r.ZERO,history,group,True)
                history += learn
                for i,row in enumerate(rows):
                    orig = ledger[f"{i}-{source}"][g]
                    self.assertEqual(row["action"] if row else None,orig["vote"])
                    if row:
                        self.assertEqual(sum(map(Q,row["costs"])),Q(orig["audit"]["regret"]))
                        self.assertEqual(row["gain"],orig["audit"]["realized"])

    def test_stop_on_wave(self):
        result = r.run(r.data(),lambda x:responses(x,x))
        self.assertTrue(result["stopped"])
        self.assertEqual(result["budget"]["calls"],3)
        def blocked(prompts):
            out = responses(prompts)
            first = next(iter(out.values()))
            first.update(problems=["unexpected_tool"],error="unexpected_tool",program=None)
            return out
        self.assertEqual(r.run(r.data(),blocked)["budget"]["calls"],3)

    def test_future_information(self):
        history = (exposure.Outcome(True,True,False,Q(1),Q(-3)),)
        offers = ((Q(1),Q(1),Q(2),Q(1)),(Q(1),Q(1),Q(1),Q(9)),None,None)
        future = (offers[0][:3]+(Q(-900),),offers[1],None,None)
        def choose(wave):
            actual,seen,_ = exposure.wave(TREE,history,wave,True)
            return [x.action for x in actual+seen]
        self.assertEqual(choose(offers),choose(future))
