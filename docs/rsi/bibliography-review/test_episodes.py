"""Independent nested review checks using invented rankings only."""
from copy import deepcopy
import json
from unittest import TestCase

import numpy as np

import episodes as e
import learning as l


U = 30240
REVERSE = dict(l.START, base=[0, 100]+[0]*10)


def question(sign, neutral=False):
    """Columns zero and one choose opposite ends. A neutral reference misses both."""
    x = np.zeros((7, 12), dtype=np.int16)
    x[:, 0] = np.arange(1000, 300, -100)
    x[:, 1] = x[::-1, 0]
    if neutral:
        x[1:6, 2] = 1000
    target = np.zeros(7, dtype=bool)
    if sign:
        target[-1 if sign > 0 else 0] = True
    left, right = int(sign < 0), int(sign > 0)
    base = 0 if neutral else left
    return e.Query(x, target, base, (left, right, base)+(left,)*9)


def panel(stages, width=1, neutral=False):
    blocks = []
    for row in stages:
        for difference in row:
            assert abs(difference) <= width
            blocks.append([question(difference if j < abs(difference) else 0, neutral)
                           for j in range(width)])
    return blocks


def scalar(stage, tick):
    """Charge only decisions actually reached under the initial review."""
    a, b, c, d = stage
    votes = [a > 0, a+b > 0, a+b+c > 0]
    action = votes.index(False) if False in votes else 3
    gains = [0, b, b+c, b+c+d]
    losses = [0]*6
    for j in range(min(action+1, 3)):
        value = max(gains[j+1:])-gains[j]
        advanced = j < action
        losses[2*j+int(advanced)] = max(0, -value if advanced else value)*tick
    return dict(votes=votes, action=action, realized=gains[action]*tick,
                costs=losses, prefix=[v*tick for v in stage], cuts=[0]*3)


class Lower(TestCase):
    def test_exact_scales_and_bundles(self):
        for width in range(1, 11):
            for r in range(1, 6):
                tick = 604800//width
                self.assertEqual(e.blocks([[None]*width]*(16*r)), (r, width, tick))
                a = [dict(realized=(k-5)*tick) for k in range(4*r)]
                b = [dict(realized=(k%3)*tick) for k in range(4*r)]
                expected = [sum((k-5-k%3)*tick for k in range(j, j+r))//(4*r)
                            for j in range(0, 4*r, r)]
                self.assertEqual(e.gains(a, b), expected)
                self.assertEqual(e.gains(b, a), [-v for v in expected])
        for args in ((-1, 2), (1, 0), (4, -2), (3.9, 3), (6, 3.0), (True, 1)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                e.divide(*args)
        for blocks in ([[None]]*15, [[]]*16, [[None]*11]*16,
                       [[None]]*15+[[None, None]], [[None]]*96):
            with self.assertRaises(ValueError):
                e.blocks(blocks)
        with self.assertRaises(ValueError):
            e.gains([dict(realized=1)]*4, [dict(realized=0)]*4)

    def test_stage_costs_reports_and_actions(self):
        stages = [(0, 1, 2, 3), (1, -2, 0, 0), (1, -1, 1, 3), (2, 0, -3, 0),
                  (1, 0, -3, 3), (1, 0, 0, -4), (0, -2, 1, 0), (1, 1, 1, 1)]
        path = e.lower(panel(stages, 4), REVERSE, relearn=False)
        totals = [0]*6
        for row, stage in zip(path, stages, strict=True):
            expected = scalar(stage, 5*U)
            self.assertEqual({k: row[k] for k in expected}, expected)
            self.assertEqual(row["own"], [max(v, 0) for v in stage])
            self.assertEqual(row["base"], [max(-v, 0) for v in stage])
            self.assertEqual(row["cutoff_ties"], [0]*4)
            self.assertEqual(row["solo"], [0, sum(stage)*5*U]+[0]*10)
            totals = [x+y for x, y in zip(totals, expected["costs"], strict=True)]
        report = e.summarize(path, None)
        self.assertEqual(report["actions"], [2]*4)
        self.assertEqual(report["errors"], [1]*6)
        self.assertEqual(report["costs"], [round(v/(32*U), 5) for v in totals])
        self.assertEqual(report["realized"], round(sum([0, -2, -1, -3, -3, -4, 0, 3])*5/32, 5))
        self.assertEqual(report["forced"], round(sum(map(sum, stages))*5/32, 5))
        self.assertEqual(report["solo"], [0, report["forced"]]+[0]*10)

    def test_one_snapshot_for_four_blocks(self):
        tree = dict(REVERSE, base=[0]*12, update="last")
        stages = [(1, 0, 0, 1), (1, 0, 0, -3), (1, 1, 1, 1), (0, 0, 0, 0)]
        path = e.lower(panel(stages, 5), tree)
        self.assertEqual([row["weights"][1] for row in path], [0, 20, -20, 40])
        self.assertEqual(path[0]["cutoff_ties"], [5]*4)
        self.assertEqual(path[0]["own"], [0]*4)
        fixed = e.lower(panel(stages, 5), tree, adapt=False)
        self.assertTrue(all(row["weights"] == [0]*12 for row in fixed))
        changed = e.lower(panel([stages[0], (1, 0, 0, 5)]+[(-1,)*4]*2, 5), tree)
        self.assertEqual(path[0], changed[0])
        for k in ("weights", "votes", "action", "cuts"):
            self.assertEqual(path[1][k], changed[1][k])
        self.assertNotEqual(path[2]["weights"], changed[2]["weights"])

    def test_shadow_observation_penalty_and_integer_breakpoint(self):
        # A refusal at score 10U earns 10U if tried. Moving the 20U cutoff
        # costs penalty * (10U + 1), against reward 2 * 10U per completed case.
        groups = panel([(1, 2, 0, 0)]*4, 4)
        for price, waiting in ((1, 1), (2, 2)):
            tree = dict(REVERSE, review=[[2], [0, 1], [0, 0, 1]], cuts=[10, 0, 0],
                        penalty=[price, 0, 0])
            path = e.lower(groups, tree)
            self.assertEqual([r["action"] for r in path], [0]*waiting+[2]*(4-waiting))
            self.assertEqual([r["cuts"][0] for r in path],
                             [20*U]*waiting+[10*U-1]*(4-waiting))
            frozen = e.lower(groups, tree, relearn=False)
            self.assertTrue(all(r["action"] == 0 for r in frozen))


class Upper(TestCase):
    def setUp(self):
        self.first = dict(REVERSE, cuts=[1]*3, penalty=[100]*3)
        self.next = dict(l.START, review=[[1], [0, 1], [0, 0, 1]])
        self.states = e.new_states(("linked", "fresh"))

    def advance(self, g, proposed, groups):
        submissions = {arm: [deepcopy(proposed)]*6 for arm in self.states}
        prior = deepcopy(self.states)
        generated = e.step(self.states, submissions, g, panel=groups)
        replay = e.step(self.states, submissions, g,
                        paths=json.loads(json.dumps(generated[2])))
        self.assertEqual(self.states, prior)
        self.assertEqual(generated, replay)
        self.states, rows, paths = generated
        for arm in self.states:
            self.assertEqual(len(rows[arm]), 6)
            self.assertTrue(all(row == rows["linked"][0] for row in rows[arm]))
            self.assertTrue(all(s == self.states["linked"][0] for s in self.states[arm]))
        return rows["linked"][0], paths

    def test_install_restore_fail_duplicate_and_retain(self):
        first, _ = self.advance(1, self.first, panel([(1,)*4]*4, neutral=True))
        self.assertEqual(first["upper"]["prefix"], [15*U]*4)
        self.assertEqual(first["upper"]["cuts"], [0]*3)
        book, parent = self.states["linked"][0]
        self.assertEqual((book.prior, parent), (l.policy(self.first), self.first))
        # The incumbent wins monitoring. Reverting misses a profitable follow-up.
        stages = [(-1, -1, 0, 0)]*2+[(1,)*4, (-1, -1, -1, 0)]
        row, _ = self.advance(2, self.next, panel(stages, neutral=True))
        self.assertEqual(row["upper"], dict(prefix=[5*U, 5*U, -15*U, 10*U],
                         votes=[True, True, False], action=2, cuts=[U, 2*U, 3*U],
                         realized=-10*U, costs=[0, 0, 0, 5*U, 10*U, 0]))
        self.assertEqual(row["report"]["upper"], dict(gains=[5, 5, -15, 10],
                         action=2, costs=[0, 0, 0, 1.25, 2.5, 0]))
        book, parent = self.states["linked"][0]
        self.assertEqual((book.prior, parent), (l.policy(self.first), self.first))
        self.assertEqual(len(book.completed), 2)
        snapshot = deepcopy(self.states)
        groups = panel([(-1,)*4]*4, neutral=True)
        missing, paths = self.advance(3, None, groups)
        self.assertEqual(set(paths), {l.fingerprint(l.START), l.fingerprint(self.first)})
        self.assertIsNone(missing["report"])
        duplicate, paths = self.advance(4, self.first, groups)
        self.assertEqual(set(paths), {l.fingerprint(self.first)})
        self.assertIsNotNone(duplicate["report"])
        for r, tag in ((missing, "missing"), (duplicate, "duplicate")):
            self.assertEqual(r["status"], tag)
            self.assertIsNone(r["upper"])
            self.assertEqual(r["installed"], l.fingerprint(self.first))
        self.assertEqual(snapshot, self.states)
        last, _ = self.advance(5, self.next, groups)
        self.assertEqual(last["upper"]["action"], 3)
        book, parent = self.states["linked"][0]
        self.assertEqual((book.prior, parent), (l.policy(self.next), self.next))
        self.assertEqual(len(book.completed), 3)

    def test_only_retention_revises_the_prior(self):
        for action, signals in enumerate(((0, 1, 1, 1), (1, -1, 1, 1),
                                          (1, 1, -2, 1), (1, 1, 1, -1))):
            a = [dict(realized=4*v*U) for v in signals]
            b = [dict(realized=0)]*4
            book, parent, row = e.review(e.Ledger(), l.START, self.first, a, b, 1)
            expected = self.first if action == 3 else l.START
            self.assertEqual((parent, book.prior), (expected, l.policy(expected)))
            self.assertEqual(row, scalar(signals, U))
            self.assertEqual(len(book.completed), 1)

    def test_incomplete_generation_does_not_replace_or_report(self):
        self.advance(1, self.first, panel([(1,)*4]*4, neutral=True))
        snapshot = deepcopy(self.states)
        for g, proposed in enumerate((self.next, None, self.first), 2):
            row, paths = self.advance(g, proposed, [])
            mark = l.fingerprint(self.first)
            self.assertEqual(row, dict(program=proposed, parent=mark, installed=mark,
                                       status="incomplete", upper=None, report=None))
            self.assertEqual(paths, {})
            self.assertEqual(self.states, snapshot)

    def test_replacement_refits_on_all_completed_offers(self):
        baseline = [dict(realized=0)]*4
        trials = [dict(realized=4*U)]*4
        refused = [dict(realized=-4*U)]+trials[1:]
        old, parent, _ = e.review(e.Ledger(), l.START, self.first, refused, baseline, 1)
        self.assertEqual(parent, l.START)
        candidate = dict(self.next, cuts=[2, 0, 0], penalty=[0]*3)
        book, active, vote = e.review(old, parent, candidate, trials, baseline, 2)
        self.assertEqual(active, candidate)
        self.assertEqual(book.prior.cuts, (2*U, 0, 0))
        self.assertEqual(vote["cuts"], list(old.policy.cuts))
        self.assertEqual(book.completed[0], old.completed[0])
        # The earlier refused case is profitable and requires a lower cutoff.
        self.assertEqual(book.policy.cuts, (-U-1, 0, 0))

    def test_per_line_isolation(self):
        options = [self.first, l.START, None]*2
        submissions = dict(linked=options, fresh=options[::-1])
        states, rows, paths = e.step(self.states, submissions, 1,
                                     panel=panel([(1,)*4]*4, neutral=True))
        self.assertEqual(len(paths), 2)
        for arm, programs in submissions.items():
            for i, tree in enumerate(programs):
                book, parent = states[arm][i]
                self.assertEqual(len(book.completed), int(tree == self.first))
                self.assertEqual(parent, tree or l.START)
                self.assertEqual(rows[arm][i]["program"], tree)

    def test_coverage_and_provenance(self):
        submitted = {arm: [self.first]*6 for arm in self.states}
        for kwargs in ({}, dict(paths={}, panel=[]), dict(paths={"unexpected": []})):
            with self.assertRaises(ValueError):
                e.step(self.states, submitted, 1, **kwargs)
        for bad in ({"linked": [self.first]*6}, dict(submitted, fresh=[None]*5)):
            with self.assertRaises(ValueError):
                e.step(self.states, bad, 1, panel=panel([(1,)*4]*4))
