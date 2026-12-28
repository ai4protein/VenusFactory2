"""Separation of live choices, delayed feedback and policy revision."""
from dataclasses import FrozenInstanceError
from fractions import Fraction as Q
from itertools import product
import unittest

from agent.scientist.evidence_lab.decision_updater import (
    START, RIDGE, PARENTS, Updater, open_screen,
)


class UpdaterTests(unittest.TestCase):
    def setUp(self):
        self.p = [500000] * 16
        self.review = [1]*8+[0]*4
        self.case = open_screen(self.p, self.review, 500000, "word")

    def test_changes_require_displacement(self):
        self.assertEqual((self.case.current,self.case.displaced), ("local","word"))
        self.assertEqual(self.case.parent_choice("recent"), "restore")
        self.assertEqual(self.case.pick([0,0]), "keep")
        self.assertEqual(self.case.pick([1,1]), "install")
        other = open_screen(self.p,self.review,500000,"local")
        self.assertIsNone(other.displaced)
        self.assertEqual([o.action for o in other.options], ["install"])
        with self.assertRaises(ValueError):
            other.pick([0,1])
        with self.assertRaises(ValueError):
            other.close([1]*4).errors("restore")

    def test_equality_does_not_install(self):
        for initial in ("word","local"):
            state = open_screen(self.p,[1,0]*6,500000,initial)
            self.assertIsNone(state.displaced)
            self.assertEqual(state.current,initial)
            self.assertEqual(state.parent_choice("average"), "keep")

    def test_future_required_only_for_close(self):
        for invalid in (self.review+[1]*4,self.review+[0],self.review[:-1]):
            with self.assertRaises(ValueError):
                open_screen(self.p,invalid,500000,"local")
        for terminal in product((0,1),repeat=4):
            audit = self.case.close(terminal)
            self.assertIs(audit.screen,self.case)
            self.assertEqual(audit.screen.parent_choice("recent"), "restore")
            with self.assertRaises(ValueError):
                START.fit("recent",[]).choose(audit)
        with self.assertRaises(FrozenInstanceError):
            self.case.current = "word"

    def test_costs_only_charge_harmful_action(self):
        bad_return = self.case.close([1]*4)
        self.assertEqual(bad_return.losses, (Q(1,36),Q(1,36),Q(1,4)))
        self.assertEqual(bad_return.errors("restore"), (0,0,float(Q(2,9)),float(Q(2,9))))
        missed = self.case.close([0]*4)
        self.assertEqual(missed.errors("keep"), (float(Q(4,9)),0,0,float(Q(4,9))))
        self.assertEqual(missed.errors("install"), (0,0,0,float(Q(4,9))))
        other = open_screen([200000]*4+[500000]*12,self.review,500000,"word")
        self.assertGreater(other.close([0]*4).errors("install")[1],0)

    def test_fit_uses_feedback_and_preserves_parent(self):
        blank = RIDGE.fit("recent",[])
        self.assertEqual(blank.coefficients,(0,)*8)
        self.assertEqual(blank.choose(self.case),"keep")
        for parent in PARENTS:
            for bit,action in ((0,"restore"),(1,"keep")):
                fitted = RIDGE.fit(parent,[self.case.close([bit]*4)])
                self.assertEqual(fitted.choose(self.case),action)
            self.assertEqual(START.fit(parent,[]).choose(self.case),self.case.parent_choice(parent))

    def test_blank_can_still_rewrite(self):
        rewrite = Updater(dict(credit="g",score=["sub",1,"r"]))
        self.assertEqual(rewrite.fit("recent",[]).choose(self.case),"install")
        self.assertEqual(Updater(rewrite.export()),rewrite)
        self.assertEqual(Updater.decode(dict(credit="g",score='["sub",1,"r"]')),rewrite)

    def test_no_labels_or_code_in_score(self):
        for v in ('"g"','"f"','"u"','"a"','9','["call","t"]','"__import__"','1e-7','true'):
            with self.assertRaises(ValueError):
                Updater.decode(dict(credit="g",score=v))
        with self.assertRaises(ValueError):
            Updater(dict(credit="t",score="t"))
        with self.assertRaises(ValueError):
            Updater(dict(credit=["abs"]*55,score="m"))

    def test_binary_and_millionth_types(self):
        for wrong in (-1, True, 1.0, 1000001):
            with self.assertRaises(ValueError):
                open_screen([wrong]+self.p[1:],self.review,500000,"word")
            with self.assertRaises(ValueError):
                self.case.close([1,1,1,wrong])
