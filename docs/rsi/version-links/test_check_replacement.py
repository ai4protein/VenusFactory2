"""Synthetic installation audits without project data or primary decision code."""
from collections import defaultdict
from copy import deepcopy
from fractions import Fraction as Q
import unittest

import check_replacement as audit


WRITERS = ("carry", "reset", "reassign")
ZERO = {"entry": 0, "keep": 0}
BOTH = {"entry": 4, "keep": 4}
ENTRY = {"entry": 4, "keep": 0}


def slot(g, p, branch):
    return f"r{g}-p{p}-common" if g == 1 else f"r{g}-p{p}-{branch}"


def revisions(candidates):
    slots = {slot(g, p, branch): dict(program=program)
             for g, program in enumerate(candidates, 1)
             for p in range(3) for branch in WRITERS}
    return dict(slots=slots)


def episode(x, y, b, c):
    return ((tuple(map(Q, (x, y, b, c))),)*4,)*5


def known_panel():
    """Identical valid rules are real offers. The only positive gain is absolute."""
    submitted = revisions([ZERO]*5)
    episodes = (episode(1, 1, 1, 1),)*5
    episodes += (episode(1, 1, 2, 4), episode(1, 1, 6, 4))
    branches = {}
    for branch in WRITERS:
        policies = {}
        for policy in ("self", "rotated", "fixed", "joint", "accept", "withdraw", "refuse",
                       "shadow_fixed", "shadow_joint"):
            rows = []
            action = {"accept": "A", "withdraw": "W"}.get(policy, "R")
            current = ["zero"]*3
            for g in range(1, 6):
                for p in range(3):
                    name = slot(g, p, branch)
                    missing = (g, p) in ((2, 0), (4, 1))
                    old = current[p]
                    if missing:
                        submitted["slots"][name]["program"] = None
                    elif action == "A":
                        current[p] = name
                    rows.append(dict(g=g, p=p, incumbent=old, slot=name,
                                     action=None if missing else action,
                                     forced=None if missing else action == "A",
                                     next_rule=current[p], gain="0", absolute="1",
                                     signals=None if missing else ["0"]*4,
                                     costs=None if missing else ["0"]*4))
            summary = dict(absolute="1", gain="0", regret="0", counts={action: 13, "missing": 2})
            shadow = policy.startswith("shadow")
            policies[policy] = dict(rows=rows, summary=summary, final=None if shadow else current,
                                    extra=None if shadow else [["3"]*3, ["5"]*3])
        branches[branch] = policies
    return submitted, episodes, dict(insufficient=False, branches=branches)


class ReplacementTests(unittest.TestCase):
    def test_insufficient(self):
        for n in range(5):
            panel = (episode(1, 1, 1, 1),)*n
            result = audit.verify({}, panel, dict(insufficient=True, branches={}))
            self.assertEqual(result["rows"], 0)
            with self.assertRaises(ValueError):
                audit.verify({}, panel, dict(insufficient=True, branches={"carry": {}}))

    def test_hand_calculated_full_report(self):
        result = audit.verify(*known_panel())
        self.assertEqual(result, dict(episodes=7, paths=27, rows=405, insufficient=False))

    def test_reject_tampering(self):
        inputs, panel, expected = known_panel()
        for key, value in (("g", True), ("p", 1), ("slot", "zero"), ("incumbent", "wrong"),
                           ("action", "A"), ("forced", 0), ("gain", "0/1"), ("absolute", "0"),
                           ("signals", None), ("costs", None), ("next_rule", "r1-p0-common")):
            bad = deepcopy(expected)
            bad["branches"]["carry"]["self"]["rows"][0][key] = value
            with self.assertRaises(ValueError):
                audit.verify(inputs, panel, bad)
        for key, value in (("final", None), ("extra", []), ("summary", {})):
            bad = deepcopy(expected)
            bad["branches"]["reset"]["accept"][key] = value
            with self.assertRaises(ValueError):
                audit.verify(inputs, panel, bad)
        bad = deepcopy(expected)
        bad["branches"]["reassign"]["accept"]["rows"][3]["absolute"] = "0"
        with self.assertRaises(ValueError):
            audit.verify(inputs, panel, bad)

    def test_shadow_realigns_and_same_round_feedback_is_sealed(self):
        submitted = revisions([BOTH, ENTRY, ENTRY, ZERO, None])
        # On every fresh episode, zero returns 0, BOTH returns 2, ENTRY returns 1/2.
        panel = (episode(-1, -1, 1, 3),)*5
        paths = audit._expected(submitted, panel)["branches"]["carry"]
        self_rows = paths["self"]["rows"]
        self.assertEqual([r["action"] for r in self_rows], list("AAARRRAAAWWW")+[None]*3)
        self.assertEqual(self_rows[6]["signals"], ["-3/2"]*4)
        self.assertEqual(self_rows[6]["costs"], ["0", "3/4", "0", "3/4"])
        self.assertEqual(self_rows[6]["absolute"], "1/2")
        self.assertEqual(self_rows[12]["absolute"], "1/2")
        self.assertEqual(paths["self"]["extra"], [])
        for name in ("shadow_fixed", "shadow_joint"):
            shadow = paths[name]["rows"]
            self.assertEqual(shadow[6]["next_rule"], "r1-p0-common")
            self.assertEqual(shadow[9]["incumbent"], "r3-p0-carry")
            self.assertEqual(shadow[9]["signals"], ["-1/2"]*4)
            self.assertEqual(shadow[9]["action"], "R")
            self.assertIsNone(paths[name]["final"])
            self.assertIsNone(paths[name]["extra"])
        self.assertEqual(paths["fixed"]["rows"][9]["signals"], ["-2"]*4)
        self.assertEqual(paths["self"]["rows"][9]["gain"], "-1/4")

    def test_rotated_recomputes_forced_on_recipient_and_skips_missing(self):
        submitted = revisions([BOTH, BOTH, ZERO, None, None])
        submitted["slots"]["r2-p0-carry"]["program"] = ZERO
        submitted["slots"]["r2-p2-carry"]["program"] = None
        positive = episode(-1, -1, 1, 3)
        negative = episode("-3/4", "-3/4", "3/4", "-9/4")
        paths = audit._expected(submitted, (positive, negative, positive, positive, positive))
        linked, rotated = (paths["branches"]["carry"][k]["rows"] for k in ("self", "rotated"))
        self.assertEqual(linked[:6], rotated[:6])
        self.assertEqual(rotated[3]["signals"], ["3/4"]*4)
        self.assertFalse(rotated[4]["forced"])
        self.assertIsNone(rotated[5]["signals"])
        # Recipient 1's forced prediction changes under donor 0's b, yielding
        # a target 3/4 instead of 3/8. Only the former induces admission here.
        self.assertEqual(linked[7]["action"], "R")
        self.assertEqual(rotated[7]["action"], "W")
        self.assertEqual(rotated[7]["gain"], "-1")
        self.assertEqual(rotated[7]["absolute"], "1")

    def test_joint_wave_means_on_refusal(self):
        history, joint = defaultdict(list), defaultdict(Q)
        signals = {0: (Q(1), Q(1), Q(-1, 2), Q(-1)), 2: (Q(1), Q(1), Q(-1), Q(-2))}
        args = ("shadow_joint", {"zero": None}, ["zero"]*3, signals, history, joint)
        self.assertEqual(audit._batch(*args), {0: (True, True), 2: (True, True)})
        self.assertEqual(joint[True,], Q(-9, 8))
        self.assertEqual(joint[True, False], Q(-3, 2))
        self.assertEqual(audit._batch(*args), {0: (False, False), 2: (False, False)})
        self.assertEqual(joint[True,], Q(-3, 2))
        self.assertEqual(joint[True, False], Q(-3))

    def test_malformed_program_and_inputs(self):
        inputs, episodes, report = known_panel()
        with self.assertRaises(ValueError):
            audit.verify(inputs, (episode(1, 1, 1, 1)[:4],)*5, report)
        with self.assertRaises(ValueError):
            audit.verify(inputs, ((((1, 2, 3, 4),)*4,)*5,)*5, report)
        inputs["slots"]["r5-p0-reset"]["program"] = {"entry": 0, "keep": True}
        with self.assertRaises(ValueError):
            audit.verify(inputs, episodes, report)


if __name__ == "__main__":
    unittest.main()
