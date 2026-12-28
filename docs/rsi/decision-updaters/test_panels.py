"""Synthetic projection, treatment, role and lookup checks."""
import copy
import random
import unittest

from panels import (PARENTS, RIDGE, START, Updater, checked_fit, evaluate,
                    feedback, open_screen, paired)
from project_panel import build
from screen import inspect, marked, F


def example(n=6):
    rng = random.Random(47)
    def endpoint():
        return [[rng.randrange(1000001) for _ in range(16)],
                [rng.randrange(2) for _ in range(16)]]
    return dict(prior=[440000,130000],waves=[[[endpoint(),endpoint()] for i in range(n)] for g in range(4)])


class PanelTests(unittest.TestCase):
    def test_owner_validation_and_projection(self):
        data = [(dict(i=i,p=str(i//7)),[[i,i+1],[i%2,1-i%2]+([0] if i<4 else [])]) for i in range(72)]
        groups = {str(j):list(range(j,j+17)) for j in range(4,72,17)}
        train = list(range(4))
        first,flow = build(data,train,groups)
        self.assertEqual(flow["eligible"],4)
        self.assertEqual(flow["waves"],[1]*4)
        self.assertEqual(first["prior"],[500000,500000])
        data[0][1][1][2] = 1
        second,_ = build(data,train,groups)
        self.assertEqual(first,second)
        for y in ([0,0,None],[0,1,0],[True,1],[1,2],[1]):
            bad = copy.deepcopy(data)
            bad[-1][1][1] = y
            with self.subTest(y=y),self.assertRaises(ValueError):
                build(bad,train,groups)
        with self.assertRaises(ValueError):
            build(data,train,dict(groups,extra=[3]))

    def test_reassignment_preserves_all_prior_evidence(self):
        panel = example()
        views = paired(panel)
        for wave in views:
            for real,rotated in wave:
                for i,j in enumerate(real):
                    for k in (0,1):
                        for s in (0,1):
                            self.assertEqual(j[k][s].screen,rotated[i][k][s].screen)
            self.assertIsNone(feedback(START,wave,"absent"))
            self.assertNotEqual(feedback(START,wave,"matched"),feedback(START,wave,"reassigned"))

    def test_independent_screen_and_ridge(self):
        panel = example()
        stats = inspect(panel)
        self.assertFalse(stats["advance"])
        self.assertTrue(stats["conditions"]["visible"])
        self.assertEqual(stats["halves"],[[3,3]]*4)
        for wave in paired(panel):
            for rule in (RIDGE, START, Updater(dict(credit="u",score="m"))):
                for k in range(2):
                    for parent in PARENTS:
                        checked_fit(rule,parent,[j[k][0] for j in wave[0][0]])

    def test_history_presence_is_not_attribution(self):
        # Masked loses by 0.36 even though changing all audit outcomes has no effect.
        screen = open_screen([100000]*4+[400000]*12,[1]*4+[0]*8,500000,"word")
        naive = Updater(dict(credit=1,score="m"))
        self.assertEqual(naive.fit("average",[]).choose(screen),"keep")
        for label in [0,1]:
            policy = naive.fit("average",[screen.close([label]*4)])
            self.assertEqual(policy.choose(screen),"install")
        values = screen.close([1]*4).losses_by_action()
        self.assertEqual(values["keep"]-values["install"],F(36,100))

    def test_qualified_margin_and_absent_action(self):
        losses = {"keep":F(1,500),"install":F()}
        self.assertEqual(marked(losses,"install"),(True,False))
        self.assertEqual(marked(losses,"keep"),(False,True))
        self.assertEqual(marked(losses,"restore"),(False,False))
        losses["keep"] -= F(1,10**15)
        self.assertEqual(marked(losses,"install"),(False,False))

    def test_scores_not_affected_by_target_labels(self):
        one = example(5)
        other = copy.deepcopy(one)
        for j in other["waves"][0][2:]:
            for ep in j:
                ep[1][12:] = [1-v for v in ep[1][12:]]
        def scores(panel):
            a,b = paired(panel)[0]
            return evaluate(START,a[0],b[0],True)
        first = scores(one)
        second = scores(other)
        self.assertEqual([[e[:4] for e in g] for g in first],[[e[:4] for e in g] for g in second])
        self.assertNotEqual(first,second)
