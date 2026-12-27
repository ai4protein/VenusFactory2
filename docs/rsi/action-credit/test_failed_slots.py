"""Signed bounds, shared first-round calls and replayed dummy failures."""
import io
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
import numpy as np

import bank
import evaluation as ev
import failed_slots as f
import pilot as p
from test_pilot import dummy


class Lost(unittest.TestCase):
    def test_signed(self):
        low, high = -np.arange(1,6), np.arange(3,8)
        answer = f.inference({"a":-0.25},{"a":(np.zeros(5),np.ones(5),True)},(low,high))
        np.testing.assert_array_equal(answer["lower"],-high/4)
        np.testing.assert_array_equal(answer["upper"],-low/4)
        np.testing.assert_array_equal(answer["change"],-np.ones(5)/4)

    def test_bounded(self):
        def incomplete(row, *a, **kw):
            if row["id"] == "g3-p1-inherit":
                row.update(error="timeout")
                return None
            return dummy(row,*a,**kw)
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp)
            p.runner.save(root/"registration.json",{})
            batch,_ = bank.load()
            ledger = p.collect(root,batch,"d"*64,incomplete)
            result = ev.evaluate(batch,ledger)
            analysis = f.audit(batch,ledger,result)
        self.assertEqual(len(analysis["failures"]),3)
        for panel in ("first","second"):
            def item(key):
                return analysis[panel]["comparisons"]["inherit/"+key]
            self.assertEqual(item("restart/1-3")["failed_terms"],{"g3-p1-inherit":.25})
            self.assertEqual(item("sham/3-5")["failed_terms"],{"g3-p1-inherit":-.25})
            self.assertEqual(item("alone/1-3")["failed_terms"],
                             {"g1-p0-common":-.25,"g3-p1-inherit":.25})
            np.testing.assert_allclose(item("restart/1-3")["change"],
                                       np.negative(item("restart/3-5")["change"]))
