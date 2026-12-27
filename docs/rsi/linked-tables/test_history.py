"""Public integration checks using synthetic pairs and the exposed count record."""
from fractions import Fraction as Q
from itertools import product
from unittest import TestCase

from approvals import utility
from historical import views
from resources import summary
from diagnostic import REFERENCE, contrast_strength, case


class Integration(TestCase):
    def test_original_counts(self):
        for a,b,c,d,x,y in product(range(3), repeat=6):
            expected = d+y
            if a > b:
                expected = c+(x if c >= d else y)
            self.assertEqual(utility(REFERENCE, [(a,b), (c,d), (x,y)]), expected)

    def test_flip(self):
        example = [[1,0,2,0,0],[2,0,0,0,0],[1,0,1,0,0]]
        panel = {"sums":[[example]], "groups":[0]}
        for rev in (False, True):
            scale = -1 if rev else 1
            counts, signed = views(panel, 0, rev)
            row = case(0, signed["groups"][0])
            self.assertEqual(sum(row.signals), -scale)
            self.assertEqual((row.trial, row.audit), (Q(scale), Q(0)))
            self.assertEqual(counts[0][1], (0,2) if rev else (2,0))

    def test_wrongly_reassigned_but_unchanged_totals(self):
        from diagnostic import Observation
        block = tuple(Observation(str(i), (Q(1), Q()), Q(1), Q(z)) for i, z in enumerate([1,-1]))
        logs = {a: [[dict(submitted=i, active=i) for i in range(3)]]
                for a in ("aligned","rotated","entry_aligned","entry_rotated")}
        strength = contrast_strength([block], logs)
        self.assertEqual((strength["blocks_with_changed_totals"],strength["unchanged_rows"]), (0,0))

    def test_failed_attempt(self):
        rows = [dict(event=event, label="xml-0-0-0", code=500, kind="HTTPError", attempt=index)
                for event,index in (("start",1),("failed",1),("start",2),("success",2))]
        stats = summary(rows)
        self.assertEqual(stats["planned"], 1)
        self.assertEqual(stats["failed_attempts"][0]["attempt"], 1)
        with self.assertRaises(ValueError):
            summary(rows[:-1])
