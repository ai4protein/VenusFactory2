import json
from random import Random
from unittest import TestCase

from rounds import ARMS, Program, Stack, START, act, history, measures, pack, sha, waves
from brief import decode
from evolve import run
from assess import assess
from release import authorize


def sample(seed=18):
    rng = Random(seed)
    def pool():
        return [[rng.sample(range(8),8) for _ in range(4)],
                [rng.randrange(2) for _ in range(8)]]
    return [[[pool(),pool(),pool()] for _ in range(1+i%3)] for i in range(12)]


class Decisions(TestCase):
    def test_feedback_controls(self):
        wave = sample()
        active = Stack()
        linked, a = history(active,wave,"linked",True)
        swapped, b = history(active,wave,"reassigned",True)
        blind, c = history(active,wave,"uninformed",True)
        self.assertIsNone(blind)
        self.assertEqual(a,c)
        self.assertEqual(a["observations"],sum(map(len,wave)))
        self.assertEqual(a["changed"],0)
        self.assertGreater(b["changed"],0)
        self.assertEqual(linked["actions"],swapped["actions"])
        self.assertEqual(linked["fixed"],swapped["fixed"])
        self.assertNotEqual(linked["options"],swapped["options"])

    def test_no_future(self):
        for journal in sample():
            for task in journal:
                original = act(START,task,True)
                task[2][1] = [1-v for v in task[2][1]]
                self.assertEqual(original,act(START,task,True))
                current = 2 if original.previous is not None else 0
                self.assertEqual(original.current,tuple(task[2][0][current][:2]))
                if current:
                    self.assertEqual(original.previous,tuple(task[2][0][0][:2]))
                else:
                    self.assertNotEqual(original.action,"rollback")

    def test_errors(self):
        self.assertEqual(measures("rollback",(2,1,0)),[0,0,0,2,2])
        self.assertEqual(measures("retain",(0,2,1)),[0,0,2,0,2])
        self.assertEqual(measures("accept",(1,0,2)),[0,1,0,0,2])
        self.assertEqual(measures("accept",(0,1,2)),[1,0,0,0,1])
        self.assertEqual(measures("retain",(1,None,None)),[1,0,0,0,0])

    def test_stack(self):
        new = Program(dict(mix=1,gate="v"))
        root = Stack()
        after = root.revise("install",new)
        self.assertEqual(after.previous,START)
        self.assertEqual(after.revise("restore",new),root)
        self.assertIs(after.revise("keep",new),after)
        for key,p in (("install",START),("restore",new),("ignore",new)):
            with self.assertRaises(ValueError):
                root.revise(key,p)

    def test_input(self):
        args = dict(mix="1",gate="v",move="install",prediction="adoption")
        self.assertEqual(decode(Stack(),args)["program"],dict(mix=1,gate="v"))
        for bad in (dict(mix="u"),dict(gate="hidden"),dict(mix="[]"),dict(move="restore"),
                    dict(gate="1e100"),dict(mix="0.0000001"),dict(mix="false"),
                    dict(gate='["abs",3,4]'),dict(prediction="other")):
            with self.assertRaises(ValueError):
                decode(Stack(),args|bad)
        with self.assertRaises(ValueError):
            authorize("evaluation",["x"])
        with self.assertRaises(ValueError):
            authorize("calibration",["x"])

    def test_waves(self):
        panel = sample()
        order = waves(panel)
        self.assertEqual(sorted(sum(order,[])),list(range(len(panel))))
        self.assertEqual(len(order),4)
        self.assertEqual({sum(len(panel[i]) for i in w) for w in order},{6})

    def test_end_to_end(self):
        events = []
        messages = {}
        def send(jobs):
            rows = []
            for key,body,_,parser in jobs:
                messages[key] = body
                g = int(key[-1])
                result = None
                if g!=3:
                    result = parser(dict(mix=("x" if g==2 else "1"),gate="v",prediction="yield",
                                         move={1:"install",2:"keep",4:"restore"}[g]))
                rows.append(dict(case=key,request=sha(body.encode()),
                                 requested="gpt-6.3-astra",effort="ultra",rule=result,
                                 status="valid" if result else "invalid_expression"))
            return rows
        development = sample()
        frozen = run(development,send,events.append)
        self.assertEqual(len(messages),36)
        self.assertEqual(len(events),36)
        self.assertEqual(sum(x["review"] is not None for x in events),18)
        self.assertEqual(events[18]["review"]["choice"],"keep")
        self.assertIn("install",events[18]["review"]["options"])
        for row in events:
            self.assertEqual(row["request"],sha(messages[row["case"]].encode()))
        self.assertEqual(len(frozen["lines"]),9)
        results,traces = assess(json.loads(pack(frozen)),development,sample(661))
        self.assertFalse(results["passed"])
        self.assertTrue(results["criteria"]["program_moves"])
        self.assertEqual(len(traces),3)
        self.assertEqual(results["trajectory"]["linked"],results["trajectory"]["reassigned"])
        self.assertEqual(results["contrasts"]["reassigned"]["upper"],0)
        self.assertEqual(results["trajectory"]["linked"][0],results["trajectory"]["linked"][4])
        self.assertEqual(len(results["lines"][0]["changes"]),4)
        self.assertTrue(pack(results))
