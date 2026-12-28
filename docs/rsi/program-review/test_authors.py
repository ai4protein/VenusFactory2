"""All operator calls simulated, including invalid expression consumption."""
import unittest

from authors import run, complete, costs, MODEL, EFFORT, ARMS, AUDIT, digest, parse
from test_feasibility import synthetic


def mock_outputs(waves,bad=False):
    ledger=[]
    displays=[]
    def deliver(jobs):
        rows=[]
        for tag,text,fields,decoder in jobs:
            invalid=bad and tag=="judge-1-absent-2"
            rule=decoder(dict(install="a",restore='["sub","r","t"]',prediction="loss"))
            rows.append(dict(case=tag,request=digest(text.encode()),requested=MODEL,effort=EFFORT,
                             rule=None if invalid else rule,status="invalid_expression" if invalid else "valid",
                             usage=dict(input_tokens=4,output_tokens=2,total_tokens=6,
                                        cached_input_tokens=1,reasoning_output_tokens=1),
                             total_source="summed",observed_model=False,observed_effort=False,reconnections=0))
        ledger.extend(rows)
        return rows
    result=run(waves,deliver,displays.append)
    return result,ledger,displays


class MockTest(unittest.TestCase):
    def test_calls(self):
        result,ledger,events=mock_outputs(synthetic(2),True)
        self.assertEqual(len(events),36)
        report=costs(ledger)
        self.assertFalse(complete(report))
        self.assertEqual(report["all"]["usage"]["total_tokens"],216)
        self.assertEqual(report["all"]["valid"],35)
        for start in range(0,36,3):
            self.assertEqual({row["case"].split("-")[2] for row in ledger[start:start+3]},set(ARMS))
        self.assertEqual(len({e["display"] for e in events if "absent" in e["case"]}),1)
        for row in result["lines"]:
            self.assertEqual(row["active"][0],AUDIT.export())
            self.assertEqual(len(row["active"]),5)
        _,records,_=mock_outputs(synthetic(1))
        self.assertTrue(complete(costs(records)))
        records[0]["usage"]["input_tokens"]=None
        records[0]["total_source"]="reported"
        self.assertFalse(complete(costs(records)))

    def test_prediction(self):
        with self.assertRaises(ValueError):
            parse(dict(install="a",restore="r",prediction="invalid"))
