"""Offline reviewer promotion tests using synthetic versions and signals."""

from dataclasses import FrozenInstanceError
from itertools import product
import unittest

from agent.scientist.evidence_lab.program_judge import Selector
from agent.scientist.evidence_lab.reviewer_history import History, Version


def selector(install, restore):
    return Selector(dict(install=install, restore=restore))


def signal(install, restore):
    return (install, restore) + (0,) * 8


GATE = selector("a", "r")
A, B, C, D = (Version(selector(field, 0), GATE) for field in ("s", "t", "d", "e"))
ACCEPT = signal(1, 0)
REJECT = signal(-1, -1)
RESTORE = signal(0, 1)


class ReviewerHistory(unittest.TestCase):
    def test_initial_masks_unavailable_restore_before_selection(self):
        history = History(initial=A)
        self.assertEqual((history.current, history.previous, history.depth), (A, None, 0))
        self.assertEqual(history.choose(B, signal(1, 8)), "install")
        self.assertEqual(history.choose(B, signal(0, 8)), "keep")
        self.assertEqual(history.revise(B, RESTORE), history)

    def test_all_score_orders_and_duplicate_roles(self):
        initial = History(A)
        current = initial.revise(B, ACCEPT)
        for install, restore in product((-2, 0, 2), repeat=2):
            features = signal(install, restore)
            expected = ("keep", "install", "restore")[GATE.choose(features)]
            self.assertEqual(current.choose(C, features), expected)
            self.assertEqual(current.choose(A, features), "restore" if restore > 0 else "keep")
            self.assertEqual(current.choose(B, features), "repeat")
            self.assertEqual(current.choose(None, features), "failed")
        self.assertEqual(current.revise(A, signal(6, 6)), initial)
        self.assertEqual(current.revise(A, signal(6, 0)), current)
        self.assertEqual(current.revise(C, signal(6, 6)).current, C)

    def test_rejections_failures_and_repeats_do_not_enter_history(self):
        history = History(A).revise(B, ACCEPT)
        original = history
        copy = Version(Selector(B.review.export()), Selector(B.gate.export()))
        for offer, features, decision in ((C, REJECT, "keep"), (None, RESTORE, "failed"),
                                           (copy, RESTORE, "repeat")):
            self.assertEqual(history.choose(offer, features), decision)
            history = history.revise(offer, features)
            self.assertEqual(history, original)
        installed = history.revise(C, ACCEPT)
        self.assertEqual((installed.previous, installed.depth), (B, 2))
        self.assertEqual(installed.revise(D, RESTORE), original)
        self.assertEqual(original.revise(D, RESTORE), History(A))

    def test_nested_rollbacks_and_branches(self):
        first = History(A)
        second = first.revise(B, ACCEPT)
        third = second.revise(C, ACCEPT)
        fourth = third.revise(D, ACCEPT)
        self.assertEqual((fourth.current, fourth.previous, fourth.depth), (D, C, 3))
        self.assertEqual(fourth.revise(A, ACCEPT), fourth)
        self.assertEqual(fourth.revise(A, RESTORE), third)
        self.assertEqual(third.revise(D, RESTORE), second)
        self.assertEqual(second.revise(C, RESTORE), first)
        # A popped version may be explicitly proposed on a later branch.
        fork = fourth.revise(C, RESTORE).revise(B, RESTORE).revise(D, ACCEPT)
        self.assertEqual((fork.current, fork.previous, fork.depth), (D, B, 2))
        self.assertEqual(fourth.previous, C)

    def test_gate_replacement_cannot_authorize_itself(self):
        accept_all = Version(A.review, selector(1, 0))
        reject_all = Version(A.review, selector(-1, 0))
        restore_all = Version(A.review, selector(-1, 1))
        self.assertEqual(History(reject_all).choose(accept_all, ACCEPT), "keep")
        initial = History(accept_all)
        installed = initial.revise(restore_all, REJECT)
        self.assertEqual(installed.current, restore_all)
        self.assertEqual(installed.choose(reject_all, ACCEPT), "restore")
        self.assertEqual(installed.revise(reject_all, ACCEPT), initial)
        self.assertEqual(initial.choose(reject_all, REJECT), "install")

    def test_full_version_identity_and_restoration(self):
        changed = Version(B.review, selector("x", "y"))
        prior = History(A).revise(B, ACCEPT)
        installed = prior.revise(changed, ACCEPT)
        self.assertEqual(installed.depth, 2)
        self.assertEqual(installed.current.review, B.review)
        self.assertEqual(installed.choose(C, RESTORE), "keep")
        restored = installed.revise(C, (0,) * 9 + (1,))
        self.assertEqual(restored, prior)
        self.assertEqual(restored.current.gate, GATE)

    def test_version_and_history_cannot_be_mutated(self):
        obj = dict(install=["add", "a", 0], restore="r")
        version = Version(A.review, Selector(obj))
        initial = History(version)
        obj["install"][0] = "sub"
        obj["install"][1] = "r"
        initial.current.gate.export()["install"][1] = "t"
        self.assertEqual(initial.choose(C, ACCEPT), "install")
        self.assertEqual(initial.current.gate.export()["install"], ["add", "a", 0])
        with self.assertRaises(FrozenInstanceError):
            version.gate = GATE
        with self.assertRaises(FrozenInstanceError):
            initial._stack = (D,)
        self.assertEqual(initial.current, version)

    def test_invalid_versions_and_features(self):
        initial = History(A)
        for bad in (None, False, 0, {}, [], A):
            with self.assertRaises(ValueError):
                Version(bad, GATE)
            with self.assertRaises(ValueError):
                Version(GATE, bad)
        for bad in (False, 1, {}, [], GATE, (A, B)):
            with self.assertRaises(ValueError):
                History(bad)
            with self.assertRaises(ValueError):
                initial.choose(bad, ACCEPT)
            with self.assertRaises(ValueError):
                initial.revise(bad, ACCEPT)
        with self.assertRaises(ValueError):
            History(None)
        for offer in (None, A, B):
            for bad in (None, True, list(ACCEPT), ACCEPT[:9], ACCEPT + (0,),
                        signal(1.0, 0), signal(0, False), signal(1_000_001, -1_000_001)):
                with self.assertRaises(ValueError):
                    initial.choose(offer, bad)
                with self.assertRaises(ValueError):
                    initial.revise(offer, bad)
        self.assertEqual(initial, History(A))


if __name__ == "__main__":
    unittest.main()
