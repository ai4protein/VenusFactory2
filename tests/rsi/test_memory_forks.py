"""Guard the boundary between historical collection and paired continuations."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from scripts.evidence_lab import memory_forks as forks


class ScheduleTests(unittest.TestCase):
    def test_order(self):
        rows = list(forks.order())
        self.assertEqual(len(set(item[3] for item in rows)), 48)
        first = rows[::2]
        for g in range(2, 6):
            self.assertEqual(sum(j == g and arm == "record" for _, j, arm, _ in first), 3)
        for c in range(1, 7):
            self.assertEqual(sum(i == c and arm == "record" for i, _, arm, _ in first), 2)
        for a, b in zip(first, rows[1::2], strict=True):
            self.assertEqual(a[:2], b[:2])
            self.assertNotEqual(a[2], b[2])

    def test_only_past_evidence_and_same_parent(self):
        paths = {(c, "record"): [dict(after=(c, j)) for j in range(1, 6)] for c in forks.run.CHAINS}
        blocks = list(range(15))

        def memory(c, arm, path, available, menu):
            self.assertEqual(available, blocks[:len(path)*3])
            return arm, len(path)

        config = dict(menu=[], anchor=[])
        with patch.object(forks.run.panel, "prepare", return_value=(blocks, blocks)), \
                patch.object(forks.dm, "memory", side_effect=memory), \
                patch.object(forks.dm, "prompt", side_effect=lambda *a: a[-1]):
            schedule = forks.fork_inputs(paths, config, None)
        for c, g, arm, _, state, prompt, panels, names in schedule:
            self.assertEqual(state, (c, g-1))
            self.assertEqual(prompt, (arm, g-1))
            self.assertEqual(panels, blocks[3*g-3:3*g])
            self.assertEqual(names, panels)

    def test_no_dispatch_before_lock_or_after_exposure(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            complete = Mock(side_effect=AssertionError("attempted a live request"))
            with self.assertRaisesRegex((ValueError, RuntimeError), "Seal original"):
                forks.collect(base, complete=complete)
            (base/"locked.json").touch()
            (base/"transfer.json").touch()
            with patch.object(forks.run, "collect", return_value=({}, {})), \
                    patch.object(forks, "read", return_value={"rows": []}), \
                    patch.object(forks.run.panel, "Panel"), patch.object(forks, "manifest"), \
                    patch.object(forks, "fork_inputs"):
                with self.assertRaisesRegex((ValueError, RuntimeError), "Scored before forks"):
                    forks.collect(base, complete=complete)
            complete.assert_not_called()
            self.assertFalse((base/"forks").exists())
