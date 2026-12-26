from collections import Counter
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import direct_mechanisms as study


class MechanismTests(TestCase):
    def test_mistake_transitions_use_same_offers(self):
        sample = Counter({(0, 0, -7, 3): 4, (0, 1, -7, 2): 3, (0, 1, 3, -2): 5, (0, 1, 2, 0): 8})
        v = study.changes(sample, [[0, 50, 0]]*3+[[-1, 100, -1]]*3)
        first = v["counts"][1]
        self.assertEqual((first["a_zero"],first["tie"]), (4, 8))
        self.assertEqual((first["missed"], first["withdrawn_good"], first["harmful"]), (4, 3, 5))
        self.assertEqual(v["g1_to_g5"], {"missed_to_other":4, "withdrawn_good_to_other":3,
                                        "harmful_to_harmful":5, "tie_to_tie":8})
        self.assertEqual(v["adjacent"][2], v["g1_to_g5"])
        with self.assertRaises(ValueError):
            study.changes(sample, [[0, 50, 0]])

    def test_prior_shift_changes_both_identities_without_refitting(self):
        row = [(0, 1, 0, 0, 1000)]*144
        prior = [[(j-i)*50 for j in range(16)] for i in range(16)]
        policy = study.tr.policy
        program = dict(policy.INITIAL, seed=[100, 0, 0, 50, 50, 0, 0])
        fits, paths = {}, {}
        original = {"losses":{"learn":{}, "common_learn":{}}}
        for c in study.C:
            paths[f"{c}-learn"] = [dict(retained=program)]*5
            fits[f"{c}-learn"] = [dict(rule=policy.START)]+[dict(rule=program["seed"])]*5
            fits[f"{c}-common_learn"] = [dict(rule=policy.START)]*6
            original["losses"]["learn"][str(c)] = [[5.]]+[[0.]]*5
            original["losses"]["common_learn"][str(c)] = [[5.]]*6
        with patch.object(study.tr.pairs,"paired",return_value=row), patch.object(policy,"fit",side_effect=AssertionError):
            result = study.sensitivities(2023,[{}],prior,dict(checkpoints=fits),paths,original)
        self.assertEqual(result["means"]["zero"], [5.]*6)
        self.assertAlmostEqual(result["means"]["rotated"][5],5/15)
        self.assertEqual(result["paths"]["1"][5]["rotations"],[0.]*14+[5.])
