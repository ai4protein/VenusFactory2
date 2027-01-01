"""Exercise the phase boundaries on a small synthetic journal population."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import deposit_transfer as run
from test_access_archive import fixture
from test_deposit_inputs import setup, allowed


class Progress(unittest.TestCase):
    def test_fitting_shortfall(self):
        with patch.object(run, "verified_fit", return_value=(None, None, None, None, False)), \
                patch.object(run, "archive") as access:
            with self.assertRaisesRegex(ValueError, "insufficient"):
                run.observe("none", False)
            access.assert_not_called()

    def test_frozen_before_release(self):
        for invalid in (0, 1):
            with patch.object(run, "ready", side_effect=ValueError("unconfirmed")), \
                    patch.object(run, "archive") as access:
                self.assertRaises(ValueError, run.release, "key", bool(invalid))
                access.assert_not_called()
        self.assertRaises(ValueError, run.labels, [[1, 0, 1, 2]], 1)
        self.assertRaises(ValueError, run.labels, [[1, 0, 1, 1]], 2)
        self.assertRaises(ValueError, run.labels, [[1, 0, 0, True]], 1)
        self.assertRaises(ValueError, run.labels, [[1, 0, 1]], 1)

    def test_no_overwrite(self):
        with TemporaryDirectory() as path:
            target = Path(path)/"existing"
            target.write_bytes(b"fixed")
            with patch.object(run, "TALLY", target):
                for name in ("plan", "fit", "support", "decide", "replay", "release", "measure"):
                    self.assertRaises(ValueError, run.run, ["--record", name, "4"*64])
            self.assertEqual(target.read_bytes(), b"fixed")

    def test_synthetic_full_round_trip(self):
        # The synthetic placement has 32 fitting and 64 test journals.
        # Score only the first two here after verifying all projection and class checks.
        papers, panels = setup()
        counts = dict(sizes=dict(fit=32, assessment=64), distinct_members=23, largest=3,
                      fit_overlap=21, med_overlap=16, neither=32)
        _, _, records = fixture()
        original = run.inputs.extract
        stream_labels = []

        def read(assignment, collection, *, phase):
            stream_labels.append(phase)
            return original(assignment, collection, phase=phase, stream=allowed(phase, papers))

        with TemporaryDirectory() as directory, ExitStack() as st:
            base = Path(directory).resolve()
            for name in ("X", "TRAIN", "Y", "FIT", "OBSERVED", "CHOICES", "MATCHED", "RELEASED", "TALLY"):
                st.enter_context(patch.object(run, name, base/getattr(run, name).name))
            st.enter_context(patch.object(run, "TABLE", {k: base/v.name for k, v in run.TABLE.items()}))
            st.enter_context(patch.object(run.primary, "PLAN", Path(__file__).resolve()))
            st.enter_context(patch.object(run, "activate", return_value=({"results": counts}, records)))
            st.enter_context(patch.object(run, "archive", return_value=(panels, None)))
            st.enter_context(patch.object(run.inputs, "extract", side_effect=read))
            k = run.train("synthetic", True)
            obs = run.observe(k, True)
            data, ref, rules, _ = run.masked(obs)
            self.assertEqual(stream_labels, ["fit", "support"])
            self.assertNotIn("outcomes", data)
            self.assertEqual(len(data["support"]), 64)
            self.assertEqual(ref.count, 256)
            self.assertEqual(rules, records)
            self.assertRaises((FileNotFoundError, ValueError), run.release, "a"*64, True)
            self.assertEqual(stream_labels, ["fit", "support"])
            # Shorten the fixture to two journals for repeated standard and independent path generation.
            short = dict(data, support=data["support"][:2], members=data["members"][:2], contact=data["contact"][:2])
            st.enter_context(patch.object(run, "masked", return_value=(short, ref, rules, {"results": counts})))
            # The process-wide read guard is checked separately in fresh processes.
            st.enter_context(patch.object(run.paths.sys, "addaudithook"))
            key = run.decide(obs, True)
            self.assertEqual(key, run.decide(obs, False))
            self.assertFalse(run.Y.exists())
            checked = run.replay(key, True)
            self.assertFalse(run.Y.exists())
            self.assertEqual(stream_labels, ["fit", "support"])
            st.enter_context(patch.object(run.inputs, "extract", side_effect=lambda *a, **k: read(*a, **k)[:2]))
            out = run.release(checked, True)
            self.assertEqual(stream_labels, ["fit", "support", "terminal"])
            cost = run.measure(out, True)
            files, values = run.bundle(cost, full=True)
            self.assertEqual(values, short)
            self.assertEqual(len(files["cells"].splitlines()), 361)
            self.assertEqual(len(files), 4)
            run.Y.write_bytes(b"[]\n")
            with self.assertRaises(ValueError):
                run.bundle(cost)
