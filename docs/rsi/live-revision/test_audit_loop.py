"""Public historical offers with invented writer deliveries only."""

from copy import deepcopy
from fractions import Fraction as Q
import json
import unittest

import audit_loop
import loop


def _mock(questions):
    variants = [
        {"entry": 1, "keep": 1},
        {"entry": 0, "keep": 1},
        {"entry": 1, "keep": 0},
        {"entry": "u", "keep": "u"},
        {"entry": ["add", "last", "over"], "keep": ["sub", "u", "rate"]},
    ]
    jobs = {}
    for key, text in questions.items():
        generation, sequence, _ = key.split("-")
        g, s = int(generation[1:]), int(sequence[1:])
        tree = None if g == 2 and s == 1 else variants[(g+s-1) % 5]
        jobs[key] = dict(program=tree, error="timeout" if tree is None else None,
                         prompt_sha256=loop.digest(text), problems=[], reconnections=0,
                         https_retry=False, **dict.fromkeys(loop.delivery.COUNTERS))
    return jobs


class Reconstruction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = json.loads(json.dumps(loop.run(loop.data(), _mock)))
        cls.result["lock"] = "0" * 64

    def test_complete(self):
        self.assertTrue(audit_loop.verify(self.result))
        paths = self.result["paths"]
        self.assertEqual({r["action"] for line in paths.values() for r in line["path"]},
                         set("ARWF"))
        self.assertEqual(len(self.result["slots"]), 39)
        self.assertEqual(len(paths["1-masked"]["reports"]), 1)
        self.assertEqual(len(paths["1-linked"]["reports"]), 5)
        self.assertEqual(len(paths["1-linked"]["readout"]), 6)

    def test_feedback_after_rejection_and_failure(self):
        bad = deepcopy(self.result)
        a = bad["paths"]["0-linked"]
        b = bad["paths"]["0-reassigned"]
        # All first-generation donors move, but none cross the early grouping.
        # A constant rule therefore exposes exactly the same aggregate report.
        self.assertEqual(b["path"][0]["mapping"],
                         dict(changed=20, crossing=0, different_report=False))
        self.assertEqual(a["reports"][1], b["reports"][1])
        self.assertEqual(a["path"][2]["action"], "R")
        self.assertNotEqual(a["reports"][3], b["reports"][3])
        a["reports"][3] = b["reports"][3]
        with self.assertRaisesRegex(ValueError, "0-linked.reports"):
            audit_loop.verify(bad)
        bad = deepcopy(self.result)
        failed = bad["paths"]["1-linked"]
        self.assertEqual(failed["path"][1]["action"], "F")
        failed["reports"][2][0][-1] += 1
        with self.assertRaisesRegex(ValueError, "1-linked.reports"):
            audit_loop.verify(bad)

    def test_prompt_swap(self):
        bad = deepcopy(self.result)
        slots = bad["slots"]
        slots["g3-s1-masked"]["prompt_sha256"] = slots["g3-s1-linked"]["prompt_sha256"]
        with self.assertRaisesRegex(ValueError, "g3-s1-masked.prompt_sha256"):
            audit_loop.verify(bad)

    def test_forced_continuation_even_on_refusal(self):
        bad = deepcopy(self.result)
        choices = bad["paths"]["0-linked"]["path"][0]["decisions"]
        choices["refuse"][2] = True
        with self.assertRaisesRegex(ValueError, "decisions.refuse"):
            audit_loop.verify(bad)
        bad = deepcopy(self.result)
        # Numeric zero must not pass for a false flag.
        bad["paths"]["0-linked"]["path"][0]["decisions"]["self"][1] = 0
        with self.assertRaisesRegex(ValueError, "decisions.self"):
            audit_loop.verify(bad)

    def test_incorrect_installation_or_payoff(self):
        bad = deepcopy(self.result)
        row = bad["paths"]["0-linked"]["path"][1]
        self.assertEqual(row["action"], "A")
        row["installed"] = row["incumbent"]
        with self.assertRaisesRegex(ValueError, "installed"):
            audit_loop.verify(bad)
        bad = deepcopy(self.result)
        row = bad["paths"]["2-linked"]["path"][1]
        self.assertEqual(row["action"], "W")
        row["realized"] = str(Q(row["realized"]) + 1)
        with self.assertRaisesRegex(ValueError, "realized"):
            audit_loop.verify(bad)

    def test_mixed_mapping_and_final_readout(self):
        bad = deepcopy(self.result)
        bad["paths"]["0-reassigned"]["path"][0]["mapping"]["crossing"] += 1
        with self.assertRaisesRegex(ValueError, "mapping.crossing"):
            audit_loop.verify(bad)
        bad = deepcopy(self.result)
        bad["paths"]["0-linked"]["readout"][-1]["audit"]["regret"][0] = "1/0"
        with self.assertRaisesRegex(ValueError, "readout.*regret"):
            audit_loop.verify(bad)

    def test_halt_discards_incomplete_generation(self):
        waves = 0

        def interrupted(questions):
            nonlocal waves
            waves += 1
            jobs = _mock(questions)
            if waves == 3:
                for receipt in jobs.values():
                    receipt.update(program=None, error="timeout", problems=["timeout"])
            return jobs

        partial = loop.run(loop.data(), interrupted)
        self.assertTrue(partial["stopped"])
        self.assertEqual(len(partial["slots"]), 9)
        self.assertEqual({len(path) for path in partial["partial"].values()}, {1})
        self.assertTrue(audit_loop.verify(partial))
        last = list(partial["slots"])[-1]
        partial["slots"][last]["prompt_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "prompt_sha256"):
            audit_loop.verify(partial)

    def test_prediction_errors_can_overlap_but_regret_is_additive(self):
        panel = ((tuple(map(Q, (-1, 1, -2, 1))),) * 4,) * 5
        result = audit_loop._play({"entry": 1, "keep": 0}, panel)
        self.assertEqual(result.feedback[0], [0, 0, 20, 20, 20, 0, 20, 10, 0, -20])
        self.assertEqual(result.audit["regret"], ["0", "10", "10", "0"])
        self.assertEqual(result.means, (-1,) * 4)

    def test_ties_use_positions_and_keep_outcomes_together(self):
        wave = tuple((Q(i), Q(-i), Q(10+i), Q(100-i)) for i in range(4))
        mixed, info = audit_loop._reverse((wave,))
        self.assertEqual(info, {"changed": 4, "crossing": 0})
        for i, offer in enumerate(mixed[0]):
            self.assertEqual(offer, wave[i][:2] + wave[3-i][2:])


if __name__ == "__main__":
    unittest.main()
