"""Synthetic checks of fixed-parent stack reconstruction and held gains."""
from copy import deepcopy
import json
from unittest import TestCase

from check_stack import check_stack
from compare import ARMS, Program, elect, rows
import scoring


HOLD = Program(dict(offer="c", restore=0))
RESTORE = Program(dict(offer="c", restore=1))


def panel(n, z):
    # r=.2, b=.8 for recent and b=.5 for own. At z=0 a switch
    # to r gains 405 thousandths, while at z=3 it loses 495.
    return [[0, 3, 3, z] for _ in range(n)]


def fixture():
    development = [dict(train=panel(36, 1), approval=panel(24, z)) for z in (0, 3, 0, 3)]
    offers = [(RESTORE, HOLD, HOLD, None),
              (RESTORE, None, RESTORE, None),
              (HOLD, RESTORE, RESTORE, None)]
    programs = []
    for i, sequence in enumerate(offers):
        for arm in ARMS:
            previous = (HOLD,)
            updates = []
            for offer, block in zip(sequence, development, strict=True):
                previous, record = elect(previous, offer, rows(block["approval"], 24))
                updates.append(record)
            programs.append(dict(line=i, arm=arm, start=HOLD.to_data(), updates=updates))
    held = {k: [panel(12, z) for _ in range(20)] for k, z in (("title", 0), ("access", 3))}
    return development, programs, held, scoring.evaluate(programs, held, 20)


class StackAuditTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = fixture()
        cls.report = check_stack(*cls.inputs)

    def test_submitted_and_selected_have_distinct_denominators(self):
        self.assertEqual(self.report, json.loads(json.dumps(self.report)))
        for arm in ARMS:
            a, b, _, last = self.report["title"][arm]
            self.assertEqual(a["submitted"], dict(writers=[405, 405, 0], mean=270, missing=0))
            self.assertEqual(b["submitted"], dict(writers=[-405, None, 405], mean=0, missing=1))
            self.assertEqual(b["actual"], dict(writers=[-405, 0, 0], mean=-135, missing=0))
            self.assertEqual(last["submitted"], dict(writers=[None]*3, mean=None, missing=3))
            self.assertEqual(last["actual"], dict(writers=[0]*3, mean=0, missing=0))
            self.assertEqual(last["counts"]["failed"], 3)
            self.assertEqual(last["counts"]["correctable"], 0)
            self.assertEqual(self.report["access"][arm][0]["submitted"]["mean"], -330)

    def test_ties_returns_and_missed_opportunities(self):
        first, second, third, _ = self.report["access"]["paired"]
        self.assertEqual(first["counts"]["wrong_accept"], 2)
        self.assertEqual(first["counts"]["correctable"], 2)
        self.assertEqual(second["lines"][0]["choice"], "return")
        self.assertEqual(second["lines"][0]["gains"], {"hold": 0, "return": 495, "adopt": 495})
        # Failed offers cannot return. The archived hindsight still charges regret.
        blocked = second["lines"][1]
        self.assertEqual(blocked["gains"], {"hold": 0, "return": 495})
        self.assertEqual(blocked["regret"], 495)
        self.assertEqual(blocked["errors"], ["blocked_return"])
        self.assertFalse(blocked["correctable"])
        self.assertEqual(third["counts"]["missed_return"], 1)
        title = self.report["title"]["paired"][1]
        self.assertEqual(title["counts"]["wrong_return"], 1)
        self.assertEqual(title["counts"]["missed_offer"], 1)
        self.assertEqual(title["counts"]["correctable"], 2)

    def test_changed_approvals_and_held_targets_are_detected(self):
        development, programs, held, answers = self.inputs
        altered = deepcopy(development)
        altered[0]["train"][6][-1] = 3
        self.assertEqual(check_stack(altered, programs, held, answers), self.report)
        altered[0]["approval"][6][-1] = 3
        with self.assertRaises(ValueError):
            check_stack(altered, programs, held, answers)
        for endpoint in held:
            wrong = deepcopy(held)
            wrong[endpoint][0][6][-1] = 1
            with self.assertRaises(ValueError):
                check_stack(development, programs, wrong, answers)

    def test_every_hindsight_field_and_order(self):
        development, programs, held, answers = self.inputs
        for endpoint in held:
            for field, value in (("choice", "hold"), ("gain", 1), ("regret", 12), ("extra", 0)):
                wrong = deepcopy(answers)
                wrong[endpoint]["approvals"][0]["actions"][0][field] = value
                with self.assertRaises(ValueError):
                    check_stack(development, programs, held, wrong)
            wrong = deepcopy(answers)
            wrong[endpoint]["approvals"].reverse()
            with self.assertRaises(ValueError):
                check_stack(development, programs, held, wrong)

    def test_unavailable_choices_wrong_parent_and_inconsistent_stacks(self):
        development, programs, held, answers = self.inputs
        for field, value in (("choice", "adopt"), ("totals", {"hold": 0}),
                             ("depth", 2), ("active", RESTORE.to_data()), ("submitted", None)):
            # Both a return and adoption lead to HOLD, but only return wins the tie.
            bad = deepcopy(programs)
            bad[0]["updates"][1][field] = value
            with self.assertRaises(ValueError):
                check_stack(development, bad, held, answers)
        bad = deepcopy(programs)
        bad[1]["start"] = RESTORE.to_data()
        with self.assertRaises(ValueError):
            check_stack(development, bad, held, answers)
        bad = deepcopy(programs)
        bad[3]["updates"][1]["choice"] = "return"
        with self.assertRaises(ValueError):
            check_stack(development, bad, held, answers)

    def test_reject_malformed_inputs(self):
        for i, value in enumerate(([], None, {"title": []}, {"access": {}})):
            parts = list(self.inputs)
            parts[i] = value
            with self.assertRaises(ValueError):
                check_stack(*parts)
        parts = deepcopy(self.inputs)
        parts[1][0]["updates"][0]["submitted"]["restore"] = ["ifpos", 1, 1, "z"]
        with self.assertRaises(ValueError):
            check_stack(*parts)
