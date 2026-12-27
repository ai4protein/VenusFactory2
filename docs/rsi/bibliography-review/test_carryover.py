"""Check forecast attribution with independent artificial panels."""
from copy import deepcopy
from unittest import TestCase

import carryover as h
from test_forward import example,supplements


class Observe(TestCase):
    def setUp(self):
        self.records,panel = example()
        self.extra = supplements(self.records,panel)
        self.stream = list(h.calendar(self.records,self.extra,"linked",4))

    def test_all_arms_scales_and_suffixes(self):
        out = h.summarize(self.records,self.extra)
        self.assertEqual(len(out["continuation"]),96)
        self.assertEqual(len(out["attribution"]),4*6*2*(3+2))
        for row in out["continuation"]:
            self.assertGreaterEqual(row["gap"],0)
            self.assertEqual(row["regret"],row["optimum"]-row["actual"])
            if row["first"]==2:
                self.assertEqual(row["slots"],320)
            else:
                self.assertEqual(row["slots"],480 if row["weight"]=="equal" else 400)
        for r in out["attribution"]:
            if r["g"]==3:
                self.assertEqual(r["continuation"],0)
                for name in h.episodes.LOSSES:
                    self.assertEqual(r["path_"+name],r["local_"+name])

    def test_missing_and_duplicate_reach_no_decision(self):
        for line in (1,2):
            stream = list(h.calendar(self.records,self.extra,"fresh",line))
            item = h.follow(stream,1,False).timeline[0]
            self.assertEqual(item.reached,0)
            result = h.disposition(item,1,1)
            self.assertEqual([result[k] for k in result if k.endswith("_event")],["unreached"]*3)

    def test_reject_parent_and_cost_drift(self):
        for field in ("parent","installed","cost"):
            rows = deepcopy(self.stream)
            if field=="cost":
                rows[1][1]["upper"]["costs"][0] += 1
            else:
                rows[1][1][field] = "wrong"
            with self.assertRaises(ValueError):
                h.follow(rows,1,False)
        self.extra[1]["extra"] = {}
        with self.assertRaisesRegex(ValueError,"unmeasured historical option"):
            list(h.calendar(self.records,self.extra,"linked",4))
