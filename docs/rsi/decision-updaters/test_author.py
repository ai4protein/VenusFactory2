"""Authoring and scoring without a model, CLI, network or article data."""
import unittest
from unittest.mock import patch

from assess import PRESENCE, assess, comparison, measure, static
from author import Stack, decode, prompt
import evolve
from panels import ARMS, START, feedback, pack, paired, sha
from test_panels import example


def deliveries():
    requests = []
    answers = (('g','t','install'),('f','m','keep'),('v','m','restore'),('g','t','install'))
    def send(jobs):
        records = []
        for name,text,fields,parse in jobs:
            g = int(name[-1])
            status = "invalid_expression" if name.startswith("updater-1-") and g==4 else "valid"
            args = dict(zip(fields,(*answers[g-1],"regret"),strict=True))
            row = dict(case=name,status=status,rule=parse(args) if status=="valid" else None,
                       request=sha(text.encode()),requested="gpt-6.3-astra",effort="ultra",
                       reconnections=0,observed_model=False,observed_effort=False,
                       usage=dict(input_tokens=7,output_tokens=5,total_tokens=12,
                                  cached_input_tokens=2,reasoning_output_tokens=1))
            records.append(row)
        requests.extend(records)
        return records
    return send,requests


class AuthorTests(unittest.TestCase):
    def test_cannot_install_identical_or_undo_without_history(self):
        current = Stack()
        base = dict(credit='["sub","g","p"]',score='["add","p",["mul",0.5,"t"]]',prediction="loss")
        for move in ("install","restore","drop"):
            with self.assertRaises(ValueError):
                decode(current,dict(base,move=move))
        self.assertEqual(current.revise(decode(current,dict(base,move="keep"))),current)

    def test_absent_has_no_audit_channel(self):
        wave = paired(example(4))[0]
        text = prompt(Stack(),feedback(START,wave,"absent"),None)
        self.assertTrue(text.endswith(pack(dict(active=START.export(),older=None,last=None,audit=None)).decode()))
        a,b = wave
        swapped = [(list(reversed(g[0])),g[1]) for g in (a,b)]
        self.assertEqual(feedback(START,wave,"reassigned"),feedback(START,swapped,"reassigned"))
        self.assertEqual(feedback(START,wave,"matched"),feedback(START,[(g[0],[]) for g in wave],"matched"))

    def test_full_budget_and_prospective_frontier(self):
        panel = example(4)
        send,records = deliveries()
        events = []
        results = evolve.run(panel,send,events.append)
        self.assertEqual(len(records),36)
        self.assertEqual(len(events),36)
        self.assertEqual(len({v["case"] for v in events}),36)
        self.assertEqual(len({v["display"] for v in events if "absent" in v["case"]}),1)
        for line in results["lines"]:
            self.assertEqual(line["active"][0],line["active"][3])
            self.assertEqual(line["active"][1],line["active"][2])
            if line["line"]==1:
                self.assertEqual(line["active"][3],line["active"][4])
        report = assess(panel,results,records)
        from account_changes import authored
        self.assertEqual(len(authored(paired(panel)[3],results,report["qualification"])),9)
        self.assertEqual(report["accounting"]["all"]["usage"]["total_tokens"],432)
        self.assertEqual(report["accounting"]["all"]["valid"],33)
        self.assertEqual([len(r["tables"]["matched"]) for r in report["rounds"]],[2,3,4])
        self.assertFalse(report["qualification"]["advance"])
        for row in report["rounds"]:
            self.assertEqual(row["controls"]["presence"]["F"],[0.0,0.0])
        for line in results["lines"]:
            line["active"][4] = None
            line["events"][3] = None
        self.assertEqual(assess(panel,results,records),report)

    def test_no_dispatch_without_qualification(self):
        panel = example(4)
        with patch.object(evolve,"load",return_value=panel):
            with self.assertRaises(ValueError):
                evolve.qualify("synthetic")

    def test_future_fixed_winner_cannot_choose_itself(self):
        panel = example()
        first = static(panel,1)
        for row in panel["waves"][1][3:]:
            for ep in row:
                ep[1][-4:] = [1-y for y in ep[1][-4:]]
        last = static(panel,1)
        self.assertEqual(first["indices"],last["indices"])
        self.assertNotEqual(first["loss"],last["loss"])

    def test_static_rewrite_cannot_pass(self):
        wave = paired(example(4))[0]
        presence = measure(PRESENCE,wave)
        self.assertTrue(all(v==0 for v in presence["F"]))
        paths = {arm:[[presence]*4]*3 for arm in ARMS}
        status = comparison(paths,dict(static=1,ridge=1),True,True)
        self.assertFalse(status["advance"])
        self.assertFalse(status["tests"]["F_positive"])
