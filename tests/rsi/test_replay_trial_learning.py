"""Offline-only checks must agree on the archival counts and digest."""
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import replay_trial_learning as replay


class Replay(TestCase):
    def test_integrity(self):
        item = dict(groups=2, slots=78, decisions_sha256="x", verified_losses=1008,
                    max_abs_error=0., estimates={})
        with patch.object(replay, "primary", return_value=dict(arms=7, groups=2)), \
                patch.object(replay.check_trial_intervals, "verify", return_value={}), \
                patch.object(replay.check_trial_ledger, "verify",
                             return_value=dict(verified_transitions=120, decisions_sha256="x",
                                               failed_slots={}, seal_sha256="ok")), \
                patch.object(replay.check_trial_learning, "verify", return_value=item):
            self.assertEqual(replay.replay()["attempts"], 78)
            for key in ("groups", "slots", "decisions_sha256", "verified_losses"):
                with patch.dict(item, {key: 3}), self.assertRaisesRegex(ValueError, "Inconsistent"):
                    replay.replay()
