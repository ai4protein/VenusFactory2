import unittest

from test_writer import fake
from test_trial import panel
from actions import decisions
from episodes import pairs
from isolation import isolation, within_stratum


class Checks(unittest.TestCase):
    def test_original_strata_do_not_change(self):
        dev = [panel(6,i) for i in range(4)]
        waves = list(map(pairs,dev))
        bank = sum(waves,[])
        old = repr(bank)
        altered,n = within_stratum(waves)
        self.assertGreater(n,0)
        self.assertEqual(old,repr(bank))
        self.assertEqual(sorted(t for _,t in bank),sorted(t for _,t in altered))
        self.assertEqual([s for s,_ in bank],[s for s,_ in altered])

    def test_compiled_replay_matches_closed_history(self):
        dev = [panel(6,i) for i in range(4)]
        test = panel(2,123)
        programs = fake(dev)[0]
        paths = decisions(programs,dev,[s for s,_ in pairs(test)])
        result = isolation(test,dev,programs,paths)
        self.assertEqual(result["identical"],270)
        self.assertEqual(sum(result["screened_winners"].values()),6)
        paths["paired.4.warm"][0]="Z"*6
        with self.assertRaises(ValueError):
            isolation(test,dev,programs,paths)
