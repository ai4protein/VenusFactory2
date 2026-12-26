"""Checks for the public tabular projection. Only synthetic inputs are needed."""
import csv
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.evidence_lab import lineage_tables as tables


class TestTables(unittest.TestCase):
    def test_safe_format(self):
        rows=[dict(slot="one",uses=2,amount=None),dict(slot="two",uses=1,amount=-1.23)]
        raw=tables.encode(rows)
        result=list(csv.DictReader(StringIO(raw.decode())))
        self.assertEqual(result[0]["amount"],"")
        self.assertEqual(result[1]["amount"],"-1.23")
        self.assertNotIn(b"\r",raw)
        self.assertNotIn(b"None",raw)
        with self.assertRaises(ValueError):
            tables.encode([{"label":" =1+1"}])
        with self.assertRaises(ValueError):
            tables.encode([{"a":1},{"b":1}])

    def test_export(self):
        with TemporaryDirectory() as tmp:
            target=Path(tmp)/"csv"
            data=dict(example=[{"column":42}])
            with self.assertRaises(ValueError):
                tables.export(data,target)
            self.assertEqual(tables.export(data,target,True),{"example":1})
            tables.export(data,target)
            raw=target/"example.csv"
            raw.write_bytes(b"column\r\n42\r\n")
            tables.export(data,target)
            other=target/"extra.csv"
            other.touch()
            with self.assertRaises(ValueError):
                tables.export(data,target)
            raw.write_bytes(b"column\n99\n")
            with self.assertRaisesRegex(ValueError,"differs"):
                tables.export(data,target,True)
            self.assertEqual(raw.read_bytes(),b"column\n99\n")

    def test_logical_failure(self):
        h={}
        failed="g1-p01-mixed"
        calls={}
        for p in tables.PATHS:
            for arm in tables.ARMS:
                row=[]
                for g in range(5):
                    slot=failed if not g else f"g{g+1}-p{p}-{arm}"
                    error="timeout" if not g else None
                    calls[slot]={"error":error,"total_tokens":None if error else 123}
                    row.append(dict(slot=slot,error=error,before={},proposal=None,
                                    gate=[0,50,0],retained={"gate":[0,50,0]},
                                    action="failed" if error else "R",gate_action="R"))
                h[p+"-"+arm]=row
        out={"calls":[],"decisions":[]}
        ledger={"usage":calls,"histories":h}
        tables.decisions(out,{"shadow":[]},ledger)
        self.assertEqual(len(out["decisions"]),240)
        self.assertEqual(len(out["calls"]),193)
        self.assertEqual(out["calls"][0]["uses"],48)
        self.assertIsNone(out["calls"][0]["total_tokens"])
        self.assertEqual(sum(v["delivery"]=="timeout" for v in out["decisions"]),48)
        del calls[failed]
        with self.assertRaises(ValueError):
            tables.decisions({"calls":[],"decisions":[]},{"shadow":[]},ledger)


if __name__=="__main__":
    unittest.main()
