"""Selection, support, acceptance and rollback on synthetic pools."""
from fractions import Fraction as Q
import json
from random import Random
import unittest

from agent.scientist.evidence_lab.active_screening import (
    BASE, COLUMNS, Pool, Program, Session, Versions, delayed, draw, tickets,
)


class Study(unittest.TestCase):
    def setUp(self):
        self.pool = Pool(tuple((i, 7-i)*3 for i in range(8)))
        self.start = Versions()
        self.p = Program(BASE)

    def session(self, program=None, state=None):
        return Session(program or self.p, state or self.start, proposals=2, checks=2, seed=1)

    def run_four(self, program, state=None):
        session = self.session(program, state)
        for i in range(4):
            req = session.request(self.pool)
            self.assertEqual(req.phase, "proposal" if i < 2 else "check")
            session.observe(req, (0,1))
        return session.finish()[0], session

    def test_no_extra_labels_or_replays(self):
        session = self.session()
        first = session.request(self.pool)
        with self.assertRaises(ValueError):
            session.request(self.pool)
        with self.assertRaises(ValueError):
            session.observe(self.session().request(self.pool), (0,1))
        for labels in ((0,), (0,)*8, (1,2), (0,False), (0,None), [0,1]):
            with self.assertRaises(ValueError):
                session.observe(first, labels)
        self.assertFalse(session.readings)
        session.observe(first, (0,1))
        with self.assertRaises(ValueError):
            session.observe(first, (0,1))
        with self.assertRaises(ValueError):
            session.finish()
        _, full = self.run_four(self.p)
        with self.assertRaises(ValueError):
            full.request(self.pool)

    def test_arm_permissions(self):
        self.assertEqual(Program.parse(json.dumps(BASE)).export(), BASE)
        for item in (dict(BASE, sample="g"), dict(BASE, edit="d"), dict(BASE, gate="x"),
                     dict(BASE, sample=True), dict(BASE, edit=["call","x"]),
                     dict(BASE, extra=1), dict(BASE, gate=8.1)):
            with self.assertRaises(ValueError):
                Program(item)
        with self.assertRaises(ValueError):
            Program.parse('{"sample":1,"sample":8,"edit":1,"gate":0}')

    def test_real_restoration_and_ties(self):
        promote = Program(dict(BASE, edit=["sub",2,"j"], gate=1))
        later, path = self.run_four(promote)
        self.assertEqual(later.previous, self.start.active)
        self.assertEqual(later.active, path.candidate)
        self.assertNotEqual(later.active, self.start.active)
        hold, _ = self.run_four(Program(dict(BASE, gate=0)), later)
        self.assertEqual(hold.active, later.active)
        self.assertEqual(hold.previous, later.previous)
        earlier, _ = self.run_four(Program(dict(BASE, gate="t")), hold)
        self.assertEqual(earlier.active, self.start.active)
        self.assertIsNone(earlier.previous)
        again, _ = self.run_four(Program(dict(BASE, gate="t")), earlier)
        self.assertEqual(again.last[0], "hold")
        with self.assertRaises(ValueError):
            again.change("revert", COLUMNS[2])

    def test_cross_history(self):
        for action in ("adopt", "hold"):
            state = self.start.change(action, COLUMNS[0])
            if action == "adopt":
                state = state.change("revert", COLUMNS[1])
            _, session = self.run_four(self.p, state)
            records = session.readings[:2]
            diffs = delayed(state, records)
            self.assertEqual(diffs["e"], 0)
            col = "w" if action == "adopt" else "f"
            self.assertEqual(diffs[col], max(0, sum(r.gain(COLUMNS[0], COLUMNS[5])
                                                    for r in records)/2))

    def test_inclusion_support_and_jitter(self):
        rng = Random(42)
        for i in range(100):
            w = tuple(rng.randint(1,16) for j in range(8))
            pair, pi = draw(w, i)
            self.assertEqual(sum(pi), 2)
            self.assertGreater(min(pi), Q(1,16))
            self.assertEqual(pair, tuple(sorted(set(pair))))
        for w in ((0,)*8, (1,)*9, (17,)*8, ("1",)*8):
            with self.assertRaises(ValueError):
                draw(w, 0)

    def test_no_truth_on_unseen_records(self):
        path, _ = self.run_four(self.p)
        run = self.session()
        for i in range(4):
            req = run.request(self.pool)
            array = [None]*8
            array[req.pair[0]], array[req.pair[1]] = 0,1
            run.observe(req, tuple(array[j] for j in req.pair))
        self.assertEqual(run.finish()[0], path)

    def test_noop_edit_or_duplicate_alternative(self):
        state, trial = self.run_four(Program(dict(BASE, edit=-1, gate=2)))
        self.assertEqual(state.last[0], "hold")
        self.assertEqual(trial.candidate, self.start.active)
        self.assertEqual(tickets(self.p, self.pool, state), (1,)*8)
        self.assertNotEqual(tickets(self.p, self.pool, state, COLUMNS[0]), (1,)*8)
