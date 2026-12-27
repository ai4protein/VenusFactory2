"""Exhaustive small two-stage contrasts and replay on simulated submissions."""
import io
from contextlib import redirect_stdout
from itertools import product
from pathlib import Path
import tempfile
import unittest

import numpy as np
import bank
import diagnosis as d
import evaluation as e
import pilot as p
from test_pilot import dummy


class Diagnosis(unittest.TestCase):
    def test_transitions(self):
        for x,y in product("RWA",repeat=2):
            for b,c in product(range(-3,4), repeat=2):
                data = [np.array([v]) for v in (x,y,b,c,3)]
                summary = d.stage(*data)
                row = summary[x+y]
                pay = {"R":0, "W":b, "A":b+c}
                self.assertEqual(row["net"], (pay[y]-pay[x])*3)
                q = max(pay["W"],pay["A"])
                entry = (q if y != "R" else 0) - (q if x != "R" else 0)
                self.assertEqual(row["entry"], [3*max(entry,0),3*max(-entry,0)])
                residual = pay[y]-pay[x]-entry
                self.assertEqual(row["continuation"], [3*max(residual,0),3*max(-residual,0)])
                self.assertEqual(d.table({"row":summary})["row"]["changed"], float(x != y))

    def test_shape(self):
        data = [np.array([v]) for v in ("A","W",2,4,1)]
        for i in range(5):
            self.assertRaises(ValueError, d.stage, *data[:i], np.array([1,1]), *data[i+1:])

    def test_simulated(self):
        batch,_ = bank.load()
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp)
            p.runner.save(root/"registration.json", {})
            ledger = p.collect(root, batch, "c"*64, dummy)
            scores = e.evaluate(batch, ledger)
            result = d.analyze(batch, scores, ledger)
        for key in ("first","second"):
            for name in p.MAIN:
                row = result[key]["summary"][name]
                self.assertEqual(row["failed"], 2 if name == "sham" else 1)
                self.assertEqual(sum(row["votes"].values()),20-row["failed"])
                expected = scores[key]["installed"]["trajectory"][name]["overall"]
                for pair, data in row["transition"].items():
                    i,j = map(int,pair.split("-"))
                    self.assertAlmostEqual(data["installed"]["average_change"],
                                           expected[j-1][0]-expected[i-1][0])
                    self.assertEqual(data["submitted"]["average_change"],0)
