"""No manuscript, bibliography, model requests or study measurements."""
from copy import deepcopy
from unittest import TestCase

import diagnostic_trace as trace
import opportunity as op
from test_checkpoints import history, panel, LATER


class Opportunity(TestCase):
    def test_hindsight(self):
        self.assertEqual(op.spread([100,-4,6,-5]),(-1,0.5))
        self.assertEqual(op.spread([-100,1,2,3]),(0,1.5))
        self.assertEqual(op.spread([12,0,0,0]),(0,0))

    def test_width_and_half(self):
        key = trace.key(LATER["base"],LATER["pairs"])
        for width in (1,4):
            blocks = [[dict(hit=int(j<8),tested={key:[int(j>=8),0]})]*width for j in range(16)]
            self.assertEqual(op.limits(blocks,[(LATER,1)]),([0,0],[15,15]))
            with self.assertRaises(ValueError):
                op.limits(blocks[:-1],[(LATER,1)])
            with self.assertRaises(ValueError):
                op.limits(blocks,[(LATER,.99)])

    def test_reconstruct_each_recipient(self):
        h = history()
        for reverse in (True,False):
            out,table = trace.record(panel(reverse),h)
            rows = op.summarize(table,h,out["rows"])
            self.assertEqual(len(rows),16)
            for r in rows:
                self.assertLessEqual(r["floor"],0)
                self.assertGreaterEqual(r["ceiling"],0)
                self.assertGreaterEqual(r["remaining"],-1e-10)
                self.assertAlmostEqual(r["fitted_change"]-r["prior_change"],r["calibration_change"])
            invalid = deepcopy(out["rows"])
            invalid[0]["gate"]["prior_fixed"]["loss"][0] += 1
            with self.assertRaisesRegex(ValueError,"scale mismatch"):
                op.summarize(table,h,invalid)
