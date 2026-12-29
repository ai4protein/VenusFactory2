"""Full selection simulation on fictional journals, without opening any real panel."""
from copy import deepcopy
from unittest.mock import patch
import unittest

from evaluation import mask, prepare, commit, score
from test_authors import mock_outputs
from test_menu import example
from test_feasibility import synthetic


class Evaluation(unittest.TestCase):
    def test_exact_boundary(self):
        from evaluation import exact_gains, DEN
        from menu import Case
        base=DEN//4
        choices=[[[1]*9]*64]*5
        plan=dict(arms=dict(matched=[choices]*3),fixed=dict(keep=[[0]*9]*64))
        for excess in (0,1,-1):
            example=Case((0,)*10,(base,base-DEN//10000+excess,base))
            gains,approved=exact_gains(plan,[[example]*9]*64)
            self.assertEqual(approved["keep"],excess<=0)
            if not excess:
                self.assertEqual(gains["keep"],1)

    def test_no_terminal_information(self):
        data=example(2)
        held=data["waves"]
        alt=deepcopy(held)
        for wave in alt:
            for row in wave:
                for _,y in row:
                    y[16:]=[1-v for v in y[16:]]
        self.assertEqual(mask(held),mask(alt))
        with self.assertRaises(ValueError):
            prepare(data,held)
        inputs,sets,models=prepare(data,mask(held))
        paths=mock_outputs(synthetic(2))[0]
        fixed=commit(inputs,paths,synthetic(2))
        self.assertEqual(len(fixed["arms"]["matched"][0]),5)
        with patch("intervals.RESAMPLES",200):
            a=score(fixed,data,held,sets,models,paths)
            b=score(fixed,data,alt,sets,models,paths)
        self.assertEqual(len(a["expectations"]),36)
        self.assertTrue(all(x["gain"]==x["target_gain"] for x in a["expectations"]))
        self.assertNotEqual(a["scores"],b["scores"])
        self.assertFalse(a["pass_all"])
        self.assertFalse(a["tests"]["sustained"])
        self.assertFalse(a["tests"]["change_absent"])
        self.assertEqual(a["fixed"]["keep"]["n"],72)
        fixed["inputs"]="tampered"
        with self.assertRaises(ValueError):
            score(fixed,data,held,sets,models,paths)
