"""Verify which phases can access the evaluation shards or decision files."""
from unittest.mock import patch
import unittest

import decision_flow as f

a = f.a


def stand_in(names):
    if isinstance(names, str):
        names = (names,)
    return {a.ROOT/("questions_"+k+"_00.json"): "a"*64 for k in names}


class Boundary(unittest.TestCase):
    def allows(self, hook, path):
        try:
            hook("open", (path, "rb", 0))
            return True
        except PermissionError:
            return False

    def test_steps(self):
        late = next(iter(stand_in("endpoint")))
        earlier = next(iter(stand_in("support")))
        with patch.object(a, "phases", side_effect=stand_in):
            for i, name in enumerate(f.STEPS):
                inputs, outputs = f.allowed(name)
                hook = a.guard(inputs, outputs)
                for path in (late, a.SHARDS / late.name):
                    self.assertEqual(self.allows(hook, path), name == "--open")
                self.assertEqual(self.allows(hook, earlier), i >= 1)
                self.assertEqual(self.allows(hook, a.SHARDS / earlier.name), name == "--support")
                for path in f.tracks.TRACKS:
                    self.assertEqual(self.allows(hook, path), name in ("--choose", "--open"))
                for pos, record in enumerate(f.SEQUENCE):
                    self.assertEqual(self.allows(hook, record), pos <= i)
                self.assertFalse(self.allows(hook, a.AUTHOR / "batches.jsonl"))

    def test_independent_confirmations(self):
        stages = {a.ACTIONS: dict(files={}, confirm={"v": 1}),
                  a.REPEAT: dict(confirm={"v": 1}, scalar=False),
                  a.VERIFIED: dict(confirm={"v": 2}, scalar=True)}
        with patch.object(a, "fixed", return_value={}):
            with self.assertRaises(ValueError):
                f.verified_tracks(stages)
            stages[a.VERIFIED].update(confirm={"v": 1}, scalar=False)
            with self.assertRaises(ValueError):
                f.verified_tracks(stages)

    def test_early_rejection(self):
        with self.assertRaises(ValueError):
            f.main(["--open", "bad"])
        with self.assertRaises(ValueError):
            f.main(["--skip", "f"*64])


if __name__ == "__main__":
    unittest.main()
