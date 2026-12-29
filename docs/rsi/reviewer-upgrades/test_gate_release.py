from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import gate_release
from gate_release import authorized, changed, exact, mask, reconstruct


class Barrier(TestCase):
    def test_block_ineligible_archive_before_private_access(self):
        with patch("gate_release.revise.verify", return_value={"accounting": {"advance": False}}):
            with self.assertRaises(ValueError):
                authorized(False)
            with self.assertRaises(ValueError):
                reconstruct()

    def test_no_overwrite(self):
        with TemporaryDirectory() as t:
            target = Path(t)/"decisions.json"
            exact(target, [1], True)
            exact(target, [1], False)
            for create in (True, False):
                with self.assertRaises(ValueError):
                    exact(target, [0], create)

    def test_blind_involution(self):
        sample = [[[[[321456]*20, [1, 0]*10] for _ in range(2)] for _ in range(3)]]
        altered = changed(sample)
        self.assertNotEqual(sample, altered)
        self.assertEqual(mask(sample), mask(altered))
        self.assertEqual(sample, changed(altered))
        self.assertEqual(altered[0][1][1][1][-4:], [0, 1, 0, 1])
