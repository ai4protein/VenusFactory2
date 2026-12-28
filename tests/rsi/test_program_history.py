"""Synthetic checks for whole-program selection and delayed error feedback."""
from dataclasses import FrozenInstanceError, replace
from fractions import Fraction as Q
import unittest

from agent.scientist.evidence_lab.active_screening import Program
from agent.scientist.evidence_lab.program_history import (
    ACCEPT, HOLD, ROLLBACK, Batch, Event, History, total,
)


def program(sample, edit=None, gate=None):
    return Program(dict(sample=sample, edit=sample if edit is None else edit,
                        gate=sample if gate is None else gate))


ROOT, A, B, C = map(program, range(1, 5))


def score(proposal=0, check=0, target=0, adopted=0):
    return tuple(map(Q, (proposal, check, target, adopted)))


ZERO, ONE, TWO = map(score, range(3))


def batch(trial, values=(ONE, ONE, ONE), *, audit=False):
    history = trial.history
    index = 2 * len(history.events) + int(audit)
    menu = trial.programs
    return Batch(history.block, index, menu,
                 tuple(v if p is not None else None for p, v in zip(menu, values)))


def close(trial, choice, values=(ONE, ONE, ONE)):
    decision = trial.decide(batch(trial), assign=choice)
    return decision.close(batch(trial, values, audit=True))


def installed(block=0):
    return close(History(ROOT, block).offer(A), ACCEPT)


def wrong(choice, block=0):
    values = {HOLD: (ZERO, ONE, ONE),
              ACCEPT: (ONE, ZERO, TWO),
              ROLLBACK: (ONE, TWO, ZERO)}
    return close(installed(block).offer(B), choice, values[choice])


def mix(donor, witness, weight=500000):
    return ["add", ["mul", (1000000 - weight) / 1000000, donor],
            ["mul", weight / 1000000, witness]]


class Feedback(unittest.TestCase):
    def test_all_errors_and_factorial_ablations(self):
        for action in (HOLD, ACCEPT, ROLLBACK):
            history = wrong(action)
            event = history.events[-1]
            witness = ACCEPT if action == HOLD else HOLD
            self.assertEqual(event.alternative, witness)
            self.assertEqual(event.gap, Q(1))
            self.assertEqual(event.regret, Q(1 if action == HOLD else 2))
            # On a refusal, a tie of the alternatives favors acceptance.
            witness_sample = 3 if action == HOLD else 2
            revised = program(mix(4, witness_sample), 4, 4)
            for generate in (False, True):
                for approve in (False, True):
                    with self.subTest(action=action, generate=generate, approve=approve):
                        trial = history.offer(C, generate=generate, approve=approve)
                        self.assertIs(trial.prior, event)
                        self.assertEqual(trial.revision, (revised if generate else C, 0))
                        decision = trial.decide(batch(trial))
                        if approve:
                            restore_vote = {HOLD: Q(1), ACCEPT: Q(3, 2), ROLLBACK: None}
                            self.assertEqual(decision.votes, (Q(1, 2), Q(1), restore_vote[action]))
                            self.assertEqual(decision.choice, ROLLBACK if action == ACCEPT else ACCEPT)
                        else:
                            self.assertEqual(decision.votes, decision.pilot.totals())
                            self.assertEqual(decision.choice, HOLD)

    def test_regret_alone_is_not_a_mistake_and_resets_prior(self):
        history = wrong(HOLD)
        trial = history.offer(C)
        # The switch beats holding, even though restoration would do better.
        newer = close(trial, ACCEPT, (ZERO, ONE, TWO))
        event = newer.events[-1]
        self.assertEqual((event.gap, event.regret), (0, 1))
        next_trial = newer.offer(program(5))
        self.assertIs(next_trial.prior, event)
        self.assertEqual(next_trial.revision, (program(5), 0))
        self.assertEqual(next_trial.decide(batch(next_trial)).votes, (1, 1, 1))

    def test_partial_matches_only_on_disagreeing_positions(self):
        # Hold lost. The witness differs in two positions. Gate is shared.
        history = close(History(ROOT, 0).offer(program(2, 2, 1)), HOLD, (ZERO, ONE, ZERO))
        for donor, adjustment in ((program(2, 3, 1), Q(1, 4)),
                                  (program(3, 1, 3), -Q(1, 4)),
                                  (program(1, 2, 3), Q()), (C, Q())):
            trial = history.offer(donor, generate=False)
            self.assertEqual(trial.decide(batch(trial)).votes,
                             (Q(1, 2), 1 + adjustment, None))

    def test_terminal_vs_support_repairs_and_skipped_positions(self):
        for winner, expected in (
            (score(target=1), program(4, mix(4, 2), mix(4, 2))),
            (score(check=1), program(mix(4, 2), 4, 4)),
            (score(check=Q(1, 2), target=Q(1, 2)), program(mix(4, 2), 4, 4)),
        ):
            history = close(History(ROOT, 0).offer(A), HOLD, (ZERO, winner, ZERO))
            self.assertEqual(history.offer(C).revision, (expected, 0))
        # Edit already matches donor, gate already matches executed program.
        history = close(History(ROOT, 0).offer(program(2, 4, 1)), HOLD,
                        (ZERO, score(target=1), ZERO))
        self.assertEqual(history.offer(C).revision, (C, 0))

    def test_round_half_even_and_keep_unrounded_vote(self):
        for numerator, rounded in ((1, 0), (3, 2), (5, 2)):
            gap = Q(numerator, 2000000 - numerator)
            history = close(History(ROOT, 0).offer(A), HOLD, (ZERO, score(gap), ZERO))
            trial = history.offer(C)
            expected = program(mix(4, 2, rounded), 4, 4) if rounded else C
            self.assertEqual(trial.revision, (expected, 0))
            decision = trial.decide(batch(trial))
            self.assertEqual(decision.votes, (1 - gap / 2, 1, None))
            self.assertEqual(decision.choice, ACCEPT)

    def test_grafts_for_depth_and_size(self):
        deep = 4
        for _ in range(7):
            deep = ["abs", deep]
        history = close(History(ROOT, 0).offer(A), HOLD, (ZERO, score(target=1), ZERO))
        self.assertEqual(history.offer(program(4, deep, deep)).revision, (program(4, 2, 2), 2))
        # 47 nodes at depth six. Mixing would fit depth eight but exceed 48 nodes.
        wide = 4
        for _ in range(4):
            wide = ["add", wide, wide]
        wide = ["add", wide, wide[1]]
        history = close(History(ROOT, 0).offer(A), HOLD, (ZERO, ONE, ZERO))
        self.assertEqual(history.offer(program(wide, 4, 4)).revision, (program(2, 4, 4), 1))


class Decisions(unittest.TestCase):
    def test_stack_is_the_actual_chain_and_hides_all_duplicates(self):
        initial = installed()
        middle = close(initial.offer(B), ACCEPT)
        self.assertEqual(middle.stack, (ROOT, A, B))
        for donor in (ROOT, A, B, Program(ROOT.export())):
            trial = middle.offer(donor)
            self.assertEqual(trial.programs, (B, None, A))
            with self.assertRaises(ValueError):
                trial.decide(batch(trial), assign=ACCEPT)
        held = close(middle.offer(C), HOLD)
        self.assertEqual(held.stack, middle.stack)
        back = close(held.offer(C), ROLLBACK)
        self.assertEqual(back.stack, (ROOT, A))
        self.assertEqual(back.offer(B).programs, (A, B, ROOT))
        restored = close(back.offer(C), ROLLBACK)
        self.assertEqual(restored.stack, (ROOT,))
        self.assertEqual(restored.offer(ROOT).programs, (ROOT, None, None))
        alone = close(restored.offer(ROOT), HOLD).events[-1]
        self.assertEqual((alone.alternative, alone.gap, alone.regret), (HOLD, 0, 0))
        self.assertEqual(middle.stack, (ROOT, A, B))

    def test_ties_assignment_and_disabled_restore(self):
        trial = installed().offer(B)
        self.assertEqual(trial.decide(batch(trial)).choice, HOLD)
        tied = batch(trial, (ZERO, ONE, ONE))
        self.assertEqual(trial.decide(tied).choice, ACCEPT)
        pilot = batch(trial, (ONE, ZERO, TWO))
        self.assertEqual(trial.decide(pilot).choice, ROLLBACK)
        blocked = trial.decide(pilot, disable_return=True)
        self.assertEqual(blocked.choice, HOLD)
        self.assertEqual(blocked.votes, (1, 0, 2))
        # Disabling the action does not remove the common audit witness.
        closed = blocked.close(batch(trial, (ONE, ZERO, TWO), audit=True))
        self.assertEqual(closed.events[-1].alternative, ROLLBACK)
        self.assertEqual(closed.offer(C).prior.gap, 1)
        self.assertEqual(trial.decide(pilot, disable_return=True, assign=ACCEPT).selected, B)
        with self.assertRaises(ValueError):
            trial.decide(pilot, disable_return=True, assign=ROLLBACK)
        for action, selected in enumerate((A, B, ROOT)):
            self.assertEqual(trial.decide(pilot, assign=action).selected, selected)

    def test_only_pilot_commits_and_only_audit_teaches(self):
        trial = History(ROOT, 4).offer(A)
        tiny = Q(1, 10**18)
        pilot = batch(trial, (score(1, adopted=1), score(1, tiny), ZERO))
        self.assertEqual(total(pilot.values[0]), 1)
        self.assertEqual(pilot.totals(), (1, 1 + tiny, None))
        decision = trial.decide(pilot)
        self.assertEqual(decision.selected, A)
        for winner, gap in (((ONE, ZERO, ZERO), 1), ((ZERO, ONE, ZERO), 0)):
            outcome = decision.close(batch(trial, winner, audit=True))
            self.assertEqual(outcome.stack, (ROOT, A))
            self.assertEqual(outcome.offer(B).prior.gap, gap)
        self.assertIsNone(trial.prior)
        self.assertEqual(trial.history.stack, (ROOT,))
        with self.assertRaises(FrozenInstanceError):
            decision.assign = HOLD

    def test_filter_after_repair_not_before(self):
        # A raw duplicate can become eligible by repair.
        trial = wrong(HOLD).offer(A)
        self.assertIsNotNone(trial.programs[ACCEPT])
        self.assertIsNone(wrong(HOLD).offer(A, generate=False).programs[ACCEPT])
        # Conversely, a repair can recreate the incumbent.
        mixed = program(mix(4, 2), 4, 4)
        prior = close(History(mixed, 0).offer(A), HOLD, (ZERO, ONE, ZERO))
        self.assertEqual(prior.offer(C).programs, (mixed, None, None))


class Boundaries(unittest.TestCase):
    def test_reassignment_transfers_only_matching_closed_feedback(self):
        source = wrong(HOLD, 0)
        neutral = close(installed(1).offer(B), HOLD).events[-1]
        control = source.offer(C, reassigned=neutral)
        self.assertIs(control.prior, neutral)
        self.assertEqual(control.programs, (A, C, ROOT))
        self.assertEqual(control.decide(batch(control)).choice, HOLD)
        self.assertEqual(source.offer(C).decide(batch(source.offer(C))).choice, ACCEPT)
        changed = close(installed(1).offer(B), HOLD, (ZERO, ZERO, TWO)).events[-1]
        rotated = source.offer(C, reassigned=changed)
        self.assertEqual(rotated.programs, (A, program(mix(4, 1, 666667), 4, 4), ROOT))
        decision = rotated.decide(batch(rotated))
        self.assertEqual(decision.votes, (0, 1, 2))
        self.assertEqual(decision.choice, ROLLBACK)
        with self.assertRaises(ValueError):
            decision.close(replace(batch(rotated, audit=True), block=1))
        current = decision.close(batch(rotated, audit=True))
        self.assertEqual(current.block, 0)
        self.assertEqual(current.events[:-1], source.events)
        self.assertIs(current.offer(C).prior, current.events[-1])
        self.assertEqual(current.events[-1].gap, 0)

    def test_reject_nonmatching_feedback(self):
        history = wrong(HOLD)
        other = wrong(HOLD, 1).events[-1]
        wrong_step = replace(other, pilot=replace(other.pilot, index=4),
                             audit=replace(other.audit, index=5))
        for wrong_event in (object(), history.events[-1], wrong_step, wrong(ACCEPT, 1).events[-1],
                            close(installed(1).offer(C), HOLD).events[-1]):
            with self.assertRaises(ValueError):
                history.offer(C, reassigned=wrong_event)
        with self.assertRaises(ValueError):
            History(ROOT, 0).offer(C, reassigned=other)

    def test_phase_block_menu_and_reuse(self):
        trial = installed().offer(B)
        pilot, audit = batch(trial), batch(trial, audit=True)
        decision = trial.decide(pilot)
        swapped = (A, ROOT, B)
        for invalid in (None, audit, replace(pilot, block=1), replace(pilot, index=4),
                        replace(pilot, programs=swapped), trial.history.events[0].pilot):
            with self.assertRaises(ValueError):
                trial.decide(invalid)
        for invalid in (None, pilot, replace(audit, index=5), replace(audit, block=1),
                        replace(audit, programs=swapped), trial.history.events[0].audit):
            with self.assertRaises(ValueError):
                decision.close(invalid)
        next_trial = decision.close(audit).offer(B)
        self.assertEqual(next_trial.programs, trial.programs)
        with self.assertRaises(ValueError):
            next_trial.decide(pilot)
        with self.assertRaises(ValueError):
            next_trial.decide(batch(next_trial)).close(audit)
        with self.assertRaises(ValueError):
            Event(audit, replace(audit, index=4), HOLD)

    def test_no_forged_stack_chain(self):
        history = close(installed().offer(B), ACCEPT)
        first, second = history.events
        for events in ((second,), (first, first), (first, second, second), (None,), [first],
                       (replace(first, choice=HOLD), second)):
            with self.assertRaises(ValueError):
                History(ROOT, 0, events)
        for root, block in ((A, 0), (ROOT, 1)):
            with self.assertRaises(ValueError):
                History(root, block, history.events)
        # The root is deeper than the visible predecessor. Batch itself
        # cannot detect this duplicate or check which prior version is real.
        for menu in ((B, ROOT, A), (B, C, ROOT), (B, C, None), (ROOT, B, A)):
            values = tuple(ONE if p else None for p in menu)
            bogus = Event(Batch(0, 4, menu, values), Batch(0, 5, menu, values), HOLD)
            with self.assertRaises(ValueError):
                History(ROOT, 0, history.events + (bogus,))

    def test_batch_requires_complete_exact_scores(self):
        trial = History(ROOT, 0).offer(A)
        pilot = batch(trial)
        for fields in (
            dict(block=True), dict(block=-1), dict(index=0.0), dict(index=-2),
            dict(programs=list(pilot.programs)), dict(values=list(pilot.values)),
            dict(programs=(ROOT, A)), dict(values=(ONE, ZERO)),
            dict(programs=(ROOT, program(1), None)), dict(programs=(ROOT, {}, None)),
            dict(programs=(None, A, None), values=(None, ONE, None)),
            dict(values=(None, ONE, None)), dict(values=(ONE, ONE, ZERO)),
        ):
            with self.assertRaises(ValueError):
                replace(pilot, **fields)
        for bad in (list(ONE), ONE[:3], ONE + (Q(),), (1, *ONE[1:]), (True, *ONE[1:]),
                    (1.0, *ONE[1:]), score(-1), score(check=3), score(target=3),
                    score(adopted=Q(1001, 1000))):
            with self.assertRaises(ValueError):
                replace(pilot, values=(bad, ONE, None))
        self.assertEqual(total(score(2, 2, 2, 1)), 6)

    def test_invalid_control_arguments(self):
        start = History(ROOT, 0)
        trial = start.offer(A)
        pilot, audit = batch(trial), batch(trial, audit=True)
        for root, block in ((None, 0), (ROOT, False), (ROOT, -1)):
            with self.assertRaises(ValueError):
                History(root, block)
        with self.assertRaises(ValueError):
            start.offer(A.export())
        for flags in (dict(generate=1), dict(approve=None)):
            with self.assertRaises(ValueError):
                start.offer(A, **flags)
        with self.assertRaises(ValueError):
            trial.decide(pilot, disable_return=0)
        for invalid in (True, "hold", -1, ROLLBACK, 3, 1.0):
            with self.assertRaises(ValueError):
                trial.decide(pilot, assign=invalid)
            with self.assertRaises(ValueError):
                Event(pilot, audit, invalid)


if __name__ == "__main__":
    unittest.main()
