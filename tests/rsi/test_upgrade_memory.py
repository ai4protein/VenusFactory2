"""Synthetic checks for offline program acceptance, rejection and rollback."""
from dataclasses import FrozenInstanceError
from random import Random
from unittest import TestCase

from agent.scientist.evidence_lab.upgrade_memory import Memory, initial


MODES = ("cumulative", "recent", "point")


def batch(*losses):
    return (losses,) * 4


def visible(state):
    return state.generation, state.active, state.stack, state.action


class UpgradeMemoryTests(TestCase):
    def test_immutable_branches_and_final_generation(self):
        start = initial()
        self.assertIsInstance(start, Memory)
        one = start.after(batch(10, 3, 0, 0), mode="cumulative")
        other = start.after(batch(10, 10, 0, 0), mode="cumulative")
        two = one.after(batch(10, 3, 1, 0), mode="cumulative")
        three = two.after(batch(10, 3, 1, 0), mode="cumulative")
        self.assertEqual(visible(start), (0, 0, (0,), "start"))
        self.assertEqual(visible(one), (1, 1, (0, 1), "accept"))
        self.assertEqual(visible(other), (1, 0, (0,), "reject"))
        self.assertEqual(visible(two), (2, 2, (0, 1, 2), "accept"))
        self.assertEqual(visible(three), (3, 3, (0, 1, 2, 3), "accept"))
        with self.assertRaises(FrozenInstanceError):
            one.stack = (0,)
        with self.assertRaises(FrozenInstanceError):
            two.action = "reject"
        with self.assertRaises(ValueError):
            three.after(batch(0, 0, 0, 0), mode="point")

    def test_tie_priority_and_displaced_program_is_unavailable(self):
        one = initial().after(batch(10, 1, 0, 0), mode="recent")
        tied = one.after(batch(1, 1, 1, 0), mode="recent")
        self.assertEqual(visible(tied), (2, 1, (0, 1), "reject"))
        rolled = one.after(batch(1, 2, 1, 0), mode="recent")
        self.assertEqual(visible(rolled), (2, 0, (0,), "rollback"))
        last = rolled.after(batch(5, 0, 1, 3), mode="recent")
        self.assertEqual(visible(last), (3, 3, (0, 3), "accept"))

    def test_rollback_only_to_immediate_predecessor(self):
        one = initial().after(batch(3, 2, 0, 0), mode="recent")
        two = one.after(batch(3, 2, 1, 0), mode="recent")
        three = two.after(batch(0, 1, 3, 2), mode="recent")
        self.assertEqual(visible(three), (3, 1, (0, 1), "rollback"))

    def test_veto_does_not_install_robust_runner_up(self):
        first = batch(11, 10, 10, 0)
        second = ((8, 10, 0, 0),) + ((8, 10, 10, 0),) * 3
        for mode in MODES:
            one = initial().after(first, mode=mode)
            two = one.after(second, mode=mode)
            # Program 2 wins by ten, all from one episode. Without that
            # episode it ties program 1. Program 0 would pass either guard.
            expected = (2, 2, (0, 1, 2), "accept") if mode == "point" else (2, 1, (0, 1), "reject")
            self.assertEqual(visible(two), expected)

    def test_rollback_also_requires_robust_improvement(self):
        first = batch(11, 10, 100, 0)
        second = ((0, 10, 100, 0),) + ((11, 10, 100, 0),) * 3
        for mode in MODES:
            result = initial().after(first, mode=mode).after(second, mode=mode)
            self.assertEqual(result.action, "rollback" if mode == "point" else "reject")

    def test_future_columns_wait_for_release_and_then_replay_prior_losses(self):
        for mode in MODES:
            # The same first two columns must produce the same first decision.
            a = initial().after(batch(10, 1, 0, 14400), mode=mode)
            b = initial().after(batch(10, 1, 30, 0), mode=mode)
            self.assertEqual(visible(a), visible(b))
            self.assertEqual(a.active, 1)
            aa = a.after(batch(10, 4, 0, 14400), mode=mode)
            bb = b.after(batch(10, 4, 0, 0), mode=mode)
            self.assertEqual(aa.active, 2)
            self.assertEqual(bb.active, 2 if mode == "recent" else 1)
            # Column 3 changes both prior batches without changing either decision.
            cc = initial().after(batch(10, 1, 0, 0), mode=mode).after(batch(10, 4, 0, 0), mode=mode)
            self.assertEqual(visible(cc), visible(aa))

    def test_all_modes_against_explicit_episode_deletions(self):
        rng = Random(257)
        for mode in MODES:
            for _ in range(64):
                history, stack = [], [0]
                state = initial()
                for generation in range(1, 4):
                    episodes = tuple(tuple(rng.randrange(6) for _ in range(4)) for _ in range(4))
                    history.extend(episodes)
                    use = list(episodes) if mode == "recent" else history
                    options = stack[::-1][:2] + [generation]
                    sums = [sum(row[i] for row in use) for i in options]
                    chosen = options[sums.index(min(sums))]
                    if mode != "point":
                        for i in range(len(use)):
                            rest = use[:i] + use[i+1:]
                            if sum(row[chosen] for row in rest) >= sum(row[stack[-1]] for row in rest):
                                chosen = stack[-1]
                                break
                    if chosen == stack[-1]:
                        action = "reject"
                    elif chosen == generation:
                        stack.append(chosen)
                        action = "accept"
                    else:
                        stack.pop()
                        action = "rollback"
                    state = state.after(episodes, mode=mode)
                    self.assertEqual(visible(state), (generation, stack[-1], tuple(stack), action))

    def test_invalid_arguments(self):
        start = initial()
        valid = batch(0, 1, 2, 14400)
        for rows in (None, list(valid), valid[:3], valid + valid[:1],
                     batch(0, 1, 2), batch(0, 1, 2, 3, 4), (list(valid[0]),)*4):
            with self.assertRaises(ValueError):
                start.after(rows, mode="cumulative")
        for value in (True, False, 1.0, -1, 14401, "0", None):
            with self.assertRaises(ValueError):
                start.after(batch(0, 1, 2, value), mode="recent")
        for mode in (None, "all", "RECENT", 1, []):
            with self.assertRaises(ValueError):
                start.after(valid, mode=mode)
        with self.assertRaises(TypeError):
            start.after(valid, "point")
