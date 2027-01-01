from itertools import product
from unittest import TestCase

from agent.scientist.evidence_lab import audit_policy as p
from agent.scientist.evidence_lab import forecast_review as q
from agent.scientist.evidence_lab import forecast_trajectory as t


def draft(rank="100a", install="10", restore="0", update="100e"):
    return p.Rule.parse(dict(rank=rank, probe="20u", install=install, restore=restore,
                             update=update, select="1j"))


def task(levels=(1, 0, 1, 0)):
    return t.Task(tuple(q.Case(500, 800, 200, 410, (0,)*8) for _ in range(8)), levels)


class Authority(TestCase):
    def test_accept_return_and_transfer(self):
        start, back = draft(), draft("100b", "5", "20")
        pieces = (start, back, draft(), None, draft("100c"))
        current = t.sequence(task(), pieces)
        self.assertEqual([v.choice for v in current], [1, 2, 0, 1])
        self.assertEqual([v.actor for v in current], [0, 1, 0, 0])
        self.assertEqual([v.version for v in current], [1, 0, 0, 4])
        self.assertEqual(current[-1].predictions, task().forecasts(pieces[4])[4:])
        frozen = t.sequence(task(), pieces, authority="frozen")
        self.assertEqual([v.actor for v in frozen], [0]*4)
        self.assertEqual([v.choice for v in frozen], [1, 1, 0, 1])
        self.assertEqual(frozen[2].positions, (2, None, 1))

    def test_past_memory_replayed_by_new_authority(self):
        first = draft("100a", update="100e")
        second = draft("100b", update="-100e")
        z = t.sequence(task((0, 1, 1, 1)), (first, second, None, None, None))
        self.assertEqual(z[0].choice, 1)
        self.assertEqual(z[1].memory, (1000, 0))
        no = t.sequence(task((0, 1, 1, 1)), (first, second, None, None, None), authority="forget")
        self.assertEqual(no[1].memory, (0, 0))
        self.assertEqual(z[1].menu, no[1].menu)

    def test_only_current_and_previous_installed_available(self):
        rules = (draft(install="-1", restore="100"), None, draft(), None, draft())
        for v in t.sequence(task(), rules):
            self.assertEqual(v.version, 0)
            self.assertIsNone(v.positions[2])
            self.assertEqual(v.memory[1], 0)

    def test_direct_and_causal(self):
        rules = (draft(), draft("100c", "-1", "1"), None, draft("100b"), draft())
        for values in product((0, 1), repeat=4):
            trial = task(values)
            for mode in ("active", "frozen", "empirical", "forget"):
                original = t.sequence(trial, rules, authority=mode)
                for n in range(1, 4):
                    changed = task(values[:n]+tuple(1-i for i in values[n:]))
                    self.assertEqual(original[:n], t.sequence(changed, rules, authority=mode)[:n])
                for step in original:
                    if mode == "empirical":
                        self.assertEqual(step.choice, step.menu.empirical())
                    self.assertEqual(len(step.export()), 5)
            cold = t.sequence(trial, rules, adapt=False)
            self.assertEqual(cold[0].predictions, (410,))

    def test_advisory_choice_does_not_change_next_menu(self):
        rules = (draft(install="-10"), draft(), draft(), draft(), draft())
        shared = tuple((s.positions, s.menu, s.choice) for s in t.sequence(task(), rules))
        a = t.advice(draft(), shared)
        b = t.advice(draft(install="-10"), shared)
        self.assertTrue(all(x.choice != y.choice for x, y in zip(a, b, strict=True)))
        self.assertEqual([v.menu for v in a], [v.menu for v in b])
        self.assertEqual([v.positions for v in a], [v.positions for v in b])

    def test_task_boundaries(self):
        with self.assertRaises(ValueError):
            task((1,)*8)
        with self.assertRaises(ValueError):
            task((False,)*4)
        with self.assertRaises(ValueError):
            t.sequence(task(), (None,)*5)
        with self.assertRaises(ValueError):
            t.sequence(task(), (draft(),)*5, authority="best")
        with self.assertRaises(ValueError):
            t.advice(draft(), ())
