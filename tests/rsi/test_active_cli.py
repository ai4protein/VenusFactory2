"""Synthetic in-memory protocol tests. No file inputs, services or model calls."""
from fractions import Fraction
from io import StringIO
import json
from random import Random
import sys
import unittest
from unittest.mock import patch

from agent.scientist.evidence_lab import active_cli as cli
from agent.scientist.evidence_lab.active_screening import draw


def start(**changes):
    return dict(type="start", version=1, plan=dict(proposals=1, checks=1),
                seed=7, budget=4) | changes


def pool(i):
    return dict(type="pool", index=i, ids=list(range(8*i, 8*i+8)),
                ranks=[[j,7-j]*3 for j in range(8)])


def answer(i, pair):
    return dict(type="labels", index=i, pair=pair, labels=[1,0])


def example(offset=0, **changes):
    return [start(**changes), pool(offset), answer(offset,[3,5]),
            pool(offset+1), answer(offset+1,[0,6]), {"type":"finish"}]


def encode(rows):
    return "".join((v if isinstance(v,str) else json.dumps(v))+"\n" for v in rows)


def run(rows):
    output = StringIO()
    code = cli.run(StringIO(encode(rows)),output)
    return code,[json.loads(line) for line in output.getvalue().splitlines()]


class CliTests(unittest.TestCase):
    def reject(self, messages):
        code, events = run(messages)
        self.assertEqual(code,2)
        self.assertEqual(events[-1],dict(type="error",code="invalid_input"))
        self.assertNotIn("result",[e["type"] for e in events])
        self.assertNotIn("private",json.dumps(events))
        return events

    def test_flushed_requests_precede_labels(self):
        class Output(StringIO):
            last = ""
            def flush(self):
                self.last = self.getvalue().splitlines()[-1]
        sink = Output()
        class Input(StringIO):
            def readline(inner, size=-1):
                line = super(Input,inner).readline(size)
                data = json.loads(line)
                if data["type"] == "labels":
                    request = json.loads(sink.last)
                    self.assertEqual(request["type"],"request")
                    self.assertEqual(request["pair"],data["pair"])
                    self.assertEqual(request["index"],data["index"])
                return line
        with patch("builtins.open",side_effect=AssertionError("filesystem")), \
                patch("socket.socket",side_effect=AssertionError("network")):
            self.assertEqual(cli.run(Input(encode(example())),sink),0)
        events = list(map(json.loads,sink.getvalue().splitlines()))
        self.assertEqual([e["type"] for e in events],
                         ["ready","request","ready","request","ready","result"])
        self.assertEqual([e["remaining"] for e in events if e["type"]=="ready"], [4,2,0])
        requests = events[1:4:2]
        self.assertEqual([e["phase"] for e in requests],["proposal","check"])
        for request in requests:
            pair, pi = draw(tuple(request["weights"]), request["seed"])
            self.assertEqual(tuple(request["pair"]),pair)
            self.assertEqual(tuple(map(Fraction,request["pi"])),pi)
        self.assertEqual(events[-1]["decision"],"hold")
        self.assertEqual(events[-1]["state"]["seen"],list(range(16)))
        self.assertIsNone(events[-1]["scores"]["revert"])
        self.assertNotIn('"labels"',sink.getvalue())

    def test_adopt_revert_and_carry_forward(self):
        rule = dict(sample=1, edit=1, gate=1)
        code, rows = run(example(program=rule))
        self.assertEqual(code,0)
        first = rows[-1]
        self.assertEqual(first["decision"],"adopt")
        state = first["state"]
        self.assertEqual(state["earlier"],[[0,0,0,0,0,120]])
        self.assertEqual(state["active"],[10,10,10,10,10,70])
        self.assertEqual(state["last"]["candidate"],state["active"])
        second_config = dict(sample=1,edit=1,gate="t")
        code, rows = run(example(2,program=second_config,state=state))
        self.assertEqual(code,0)
        self.assertEqual(rows[0]["index"],2)
        second = rows[-1]
        self.assertEqual(second["used"],4)
        self.assertEqual(second["decision"],"revert")
        self.assertEqual(second["state"]["earlier"],[])
        self.assertEqual(second["state"]["active"],state["earlier"][0])
        self.assertEqual(second["state"]["last"]["base"],state["active"])
        code, rows = run(example(4,program=rule,state=second["state"]))
        self.assertEqual(code,0)
        self.assertEqual(rows[-1]["state"]["seen"],list(range(48)))

    def test_prior_state_and_record_integrity(self):
        _, rows = run(example(program=dict(sample=1,edit=1,gate=1)))
        state = rows[-1]["state"]
        self.reject(example(0,state=state))
        replay = example(2,state=state)
        replay[1]["ids"][0] = 7
        self.reject(replay)
        for bad in (dict(earlier=[]),dict(last=None),dict(seen=[0]*16),
                    dict(seen=list(reversed(range(16)))),dict(active=[120]*6),
                    dict(extra="private"),dict(last=state["last"]|dict(action="revert"))):
            self.reject([start(state=state|bad)])
        with patch.object(cli,"MAX_IDS",24):
            self.reject([start(state=state)])

    def test_plan_limits_and_reproducibility(self):
        for field,value in [("proposals",0),("checks",65),("checks",1.0),("proposals",True)]:
            self.reject([start(plan=start()["plan"]|{field:value})])
        for bad in [dict(seed=-1),dict(seed=2**64),dict(seed=False),dict(version=True),
                    dict(version=2),dict(budget=5),dict(budget=4.0),dict(program=None),
                    dict(program={"sample":1,"edit":"x","gate":"g","extra":2}),
                    dict(plan={"proposals":1,"checks":1,"retries":3}),dict(extra="private")]:
            self.reject([start(**bad)])
        rng = Random(2**64-1)
        rows = [start(seed=2**64-1,plan=dict(proposals=64,checks=64),budget=256,
                      program=dict(sample=1,edit=1,gate=1))]
        for i in range(128):
            pair,_ = draw((1,)*8,rng.getrandbits(64))
            rows.extend([pool(i),answer(i,pair)])
        rows.append(dict(type="finish"))
        code, events = run(rows)
        self.assertEqual(code,0)
        self.assertEqual(events[-1]["used"],256)
        self.assertEqual(len(events[-1]["state"]["seen"]),1024)
        self.assertEqual(run(rows),(code,events))

    def test_wrong_sequence_and_excess_input(self):
        rows = example()
        for end in range(len(rows)):
            self.reject(rows[:end])
        for messages in ([pool(0)], [start(),start()], [start(),answer(0,[3,5])],
                         rows[:2]+[pool(1)], rows[:3]+[rows[2]], rows[:3]+[pool(0)],
                         rows[:-1]+[pool(2)], rows+[pool(2)], rows+[""],
                         rows[:-1]+[dict(type="finish",extra="private")]):
            self.reject(messages)

    def test_repeated_records_and_invalid_ranks(self):
        for ids in ([0]*8,list(range(7)),list(range(7))+[True],list(range(7))+[-1],
                    list(range(7))+[2**63],["private"]*8):
            self.reject([start(),pool(0)|dict(ids=ids)])
        overlap = example()
        overlap[3]["ids"][2] = 0
        self.reject(overlap)
        for val in (1, -1, True, 0.0, "private", None):
            p = pool(0)
            p["ranks"][0][0] = val
            self.reject([start(),p])
        for extra in (dict(labels=[1]*8),dict(index=False),dict(index=1),
                      dict(ranks=[[0]*7]*8),dict(ranks=[[0]*6]*7)):
            self.reject([start(),pool(0)|extra])

    def test_only_requested_label_bits_in_order(self):
        for bad in ([1]*8, [0], [0,1,1], [0,True], [0.0,0], [0,2], [-1,0], ["1",0], "10"):
            rows = example()
            rows[2]["labels"] = bad
            self.reject(rows)
        for extra in (dict(pair=[5,3]),dict(pair=[3,6]),dict(pair=[3.0,5]),dict(index=1),
                      dict(index=False),dict(labels=[0,1],other="private"),dict(pair=None)):
            rows = example()
            rows[2].update(extra)
            self.reject(rows)

    def test_json_bounds_and_no_code_execution(self):
        valid = json.dumps(start())
        for bad in ("", "{private", "null", "[1]", valid+valid,
                    valid.replace('"seed": 7','"seed": 7, "seed": 8'),
                    valid.replace('"checks": 1','"checks": 1, "checks": 1'),
                    valid.replace('"seed": 7','"seed": NaN'),
                    valid.replace('"seed": 7','"seed": Infinity'),
                    "["*3000+"]"*3000, " "*cli.MAX_START+valid):
            self.reject([bad])
        for bad in (["exec","private"],"__import__('private')",["abs"]*10,["abs",True]):
            self.reject([start(program=dict(sample=bad,edit="x",gate="g"))])
        program = start(program=dict(sample=1,edit=1,gate=1))
        self.reject([json.dumps(program).replace('"edit": 1','"edit": 1.00000000000000001')])
        self.reject([start()," "*cli.MAX_MESSAGE+json.dumps(pool(0))])

    def test_reject_cli_arguments_without_echo(self):
        sink = StringIO()
        with patch.object(sys,"argv",["active_cli","private"]),patch.object(sys,"stdout",sink):
            self.assertEqual(cli.main(),2)
        self.assertNotIn("private",sink.getvalue())


if __name__ == "__main__":
    unittest.main()
