"""Recombination tests. Dummy replies only."""
from contextlib import redirect_stdout
import io
from itertools import product
from pathlib import Path
import tempfile
import unittest
import numpy as np

import bank
import crossover as c
from test_pilot import dummy
import pilot as p
from bank import ac


class Crossover(unittest.TestCase):
    def test_stage_swap(self):
        programs = [ac.IDENTITY,ac.SIGNED]
        for a,b in product(programs,repeat=2):
            program = ac.parse(c.crossed(a,b))
            self.assertEqual(program["trial_weight"],ac.parse(a)["trial_weight"])
            self.assertEqual(program["trial_delta"],ac.parse(a)["trial_delta"])
            self.assertEqual(program["keep_weight"],ac.parse(b)["keep_weight"])
            self.assertEqual(program["keep_delta"],ac.parse(b)["keep_delta"])

    def test_factorial(self):
        a,b,cost,d = (np.array([x,x/2]) for x in (1,5,-4,8))
        y = c.factorial(a,b,cost,d)
        np.testing.assert_array_equal(y[:,0], [7,4,-5,8,12,3])
        np.testing.assert_array_equal(y[0], y[4]+y[2])
        np.testing.assert_array_equal(y[0], y[5]+y[1])

    def test_crossed_development(self):
        def replies(row, *args, **kwargs):
            raw = dummy(row,*args,**kwargs)
            if raw and row["id"].startswith("g3-"):
                return p.wire(dict(hypothesis="t",rationale="q",falsifier="f",program=ac.SIGNED))
            return raw
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp)
            p.runner.save(root/"registration.json", {})
            batch, _ = bank.load()
            ledger = p.collect(root,batch,"b"*64,replies)
            result = c.ev.evaluate(batch,ledger)
            swap = c.analyze(batch,ledger,result)
        self.assertEqual(len(swap["pairs"]),48)
        self.assertEqual(len(swap["missing"]),3)
        for panel in ("first","second"):
            entries = swap[panel]["summary"]
            self.assertEqual(len(entries),12)
            start = np.array(entries["inherit/submitted/1-3"]["overall"])
            end = np.array(entries["inherit/submitted/3-5"]["overall"])
            np.testing.assert_allclose(start[0], -end[0])
            np.testing.assert_allclose(start[1], -end[4])
            np.testing.assert_allclose(start[3], end[3], atol=1e-14)
            np.testing.assert_allclose(start[2], -end[5])
