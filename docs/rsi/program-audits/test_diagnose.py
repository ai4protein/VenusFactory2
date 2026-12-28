"""Development outcomes must never enter the choices for an omitted journal."""
import unittest

from diagnose import F, act, learner, specialist, waves
from test_replay import fake


class DiagnosticTests(unittest.TestCase):
    def test_direct_compilation_across_active_and_displaced_states(self):
        for k in range(10):
            t = fake(k)
            t[0][0][0] = list(range(8))
            t[0][0][2] = list(reversed(range(8)))
            for flags in ([0]*8,[0]*6+[1,1],[1,1]+[0]*6):
                t[0][1] = flags
                for i in range(4):
                    self.assertEqual(set(act(specialist(i),t,True).pair()),set(t[-1][0][i][:2]))

    def test_held_group_invariance(self):
        sizes = [1,1,4,1,5,2,3]
        for omit in range(len(sizes)):
            folds = waves(sizes,omit)
            self.assertEqual(sorted(sum(folds,[])),sorted(set(range(7))-{omit}))
            data = [[F((i*k)%11,9) for k in range(5)] for i in range(7)]
            first = learner(data,range(1,5),0,sizes,omit)
            data[omit] = None
            self.assertEqual(first,learner(data,range(1,5),0,sizes,omit))

    def test_displacement_reversal_and_ties(self):
        data = [[1,2,0,0,0],[2,0,0,0,0],[1,1,0,0,0],[1,1,0,0,0],None]
        steps,best = learner(data,range(1,5),0,[1]*5,4)
        self.assertEqual(best,1)
        self.assertEqual([s["move"] for s in steps],["install","restore","keep","keep"])
        self.assertNotIn("restore",steps[2]["choices"])
        steps,best = learner([[1]*5]*5,range(1,5),0,[1]*5,4)
        self.assertEqual(best,1)
        self.assertEqual([s["move"] for s in steps],["keep"]*4)
