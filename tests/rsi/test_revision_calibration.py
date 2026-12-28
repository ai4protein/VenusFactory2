"""Public offline API. No research data or fixtures required."""

from unittest import TestCase

from agent.scientist.evidence_lab.revision_calibration import (
    Program, START, Stack, choose,
)


class RevisionCalibrationTests(TestCase):
    def setUp(self):
        self.ranks = [list(range(k,8))+list(range(k)) for k in (0,2,4,6)]
        self.word = (self.ranks,[1,1,0,0,0,0,0,0])
        self.char = (self.ranks,[0,0,0,0,1,1,0,0])
        self.other = (self.ranks,[0,0,0,0,0,0,1,1])

    def test_restore_only_after_install(self):
        rule = Program({"mix":"l","gate":"v"})
        result = choose(rule,self.char,self.word,self.ranks)
        self.assertEqual((result.action,result.pair()),("rollback",(0,1)))
        self.assertEqual(result.current,(4,5))
        self.assertEqual(result.proposal,(6,7))
        self.assertEqual(result.weights,(0,0,0,1))
        other = choose(rule,self.word,self.char,self.ranks)
        self.assertEqual(other.action,"retain")
        self.assertIsNone(other.previous)

    def test_adopt_and_ties(self):
        offer = Program({"mix":"l","gate":"v"})
        self.assertEqual(choose(offer,self.word,self.other,self.ranks).pair(),(6,7))
        tie = Program({"mix":"l","gate":1})
        self.assertEqual(choose(tie,self.char,self.other,self.ranks).action,"accept")
        tie = Program({"mix":"l","gate":0})
        self.assertEqual(choose(tie,self.char,self.other,self.ranks).action,"retain")

    def test_duplicates_and_blends(self):
        for mix in ("w","c",0):
            p = Program({"mix":mix,"gate":1})
            self.assertIsNone(choose(p,self.char,self.other,self.ranks).proposal)
        p = Program({"mix":["add","w","c"],"gate":1})
        self.assertIsNotNone(choose(p,self.char,self.other,self.ranks).proposal)

    def test_disallow_labels_as_terminal_inputs(self):
        for target in (self.other,self.ranks[:3],[[0]*8]*4):
            with self.assertRaises(ValueError):
                choose(START,self.word,self.other,target)
        with self.assertRaises(ValueError):
            choose(START,self.word,(self.ranks,[True]*8),self.ranks)

    def test_bounded_language(self):
        for expr in ("terminal",["read","v"], ["mul",9,"u"], {"code":"v"}):
            with self.assertRaises(ValueError):
                Program({"mix":1,"gate":expr})
        p = Program({"mix":["mul",8,8],"gate":["div",1,0]})
        result = choose(p,self.word,self.other,self.ranks)
        self.assertEqual(result.weights,(16,)*4)
        self.assertEqual(result.action,"retain")

    def test_multiple_program_rollbacks(self):
        first = Program({"mix":1,"gate":"u"})
        second = Program({"mix":1,"gate":"v"})
        state = Stack().revise("install",first).revise("install",second)
        self.assertIs(state.revise("keep",START),state)
        state = state.revise("restore",START)
        self.assertEqual(state.current,first)
        self.assertEqual(state.revise("restore",second),Stack())
        self.assertEqual(Program(first.export()),first)
