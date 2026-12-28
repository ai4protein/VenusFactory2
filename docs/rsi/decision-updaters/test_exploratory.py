"""Synthetic evidence only."""
from itertools import product
import unittest

from exploratory import describe, transitions
from panels import PARENTS


def sample(move,loss,*parts):
    return [[[(k,s,p,move,loss,*parts) for k,s,p in product(range(2),range(2),PARENTS)]]]


class LedgerTests(unittest.TestCase):
    def test_smaller_refusal_can_still_lose(self):
        old = sample("keep",.2,.1,0,0,.1)
        new = sample("install",.4,0,.2,0,.3)
        d = transitions(old,new)
        self.assertAlmostEqual(d["loss"],2000)
        self.assertEqual(describe(new)["harmful"],[0,12,0])
        for a,b in zip(d["parts"],(-1000,2000,0,1000),strict=True):
            self.assertAlmostEqual(a,b)
        self.assertEqual(d["signals"][1]["routes"]["keep_install"],[6,-2000])

    def test_total_unchanged_after_paired_restore(self):
        x = sample("restore",.1,0,0,0,0)
        y = sample("install",.1,0,0,0,0)
        self.assertEqual(transitions(x,y)["signals"][0]["tied_changes"],6)
        with self.assertRaises(ValueError):
            transitions(x,sample("keep",.4,0,0,0,0))
