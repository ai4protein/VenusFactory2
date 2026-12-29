from types import SimpleNamespace
from unittest import TestCase

from pathways import AUDIT, INITIAL, SHRUNK, Selector, State, Version, step, trajectory
from reports import summarize


def v(a, b):
    return Selector({"install": a, "restore": b})


class Paths(TestCase):
    def test_incumbent_and_pop(self):
        allow = SimpleNamespace(inputs=lambda *args: (4, 1) + (0,)*8)
        forbid = SimpleNamespace(inputs=lambda *args: (-4, 0) + (0,)*8)
        a = Version(SHRUNK, v(0, 1))
        b = Version(v(1, 0), v(1, 0))
        active, first = step(forbid, State(), b, 1)
        self.assertEqual(first.status, "keep")
        self.assertEqual(first.alternatives, (0, 1, None))
        active, events = trajectory(allow, [a, b, None, INITIAL])
        self.assertEqual([x.status for x in events], ["install", "restore", "failed", "repeat"])
        self.assertEqual(events[1].alternatives, (1, 2, 0))
        self.assertEqual(active.ids, (0,))
        active, events = trajectory(allow, [a, b, a, None], "audit")
        self.assertEqual(events[2].alternatives, (2, None, 1))
        self.assertEqual(events[2].status, "restore")
        self.assertEqual(events[3].alternatives, (1, None, None))
        self.assertEqual(active.ids, (0, 1))
        staged, _ = trajectory(allow, [a, b, a, None], "install")
        self.assertEqual(staged.ids, (0, 1, 2))

    def test_no_spurious_opportunities(self):
        out = summarize([(0, (20, None, None), 0), (1, (3, 6, None), 7),
                         (0, (5, None, 2), 2), (2, (9, 7, 10), 11)], 2500)
        self.assertEqual(out["cost"], [3, 3, 1])
        self.assertEqual(out["errors"], [1, 1, 1])
        self.assertEqual(out["wins"], [1, 1, 1])
        self.assertEqual(out["available"], [4, 2, 2])
        self.assertEqual(out["regret"], 9)
        self.assertEqual(out["over_keep"], -4)
