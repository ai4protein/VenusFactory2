"""Generator diagnostics from synthetic ledgers and numeric outcomes only."""
from collections import Counter
from copy import deepcopy
from itertools import permutations
import json
import unittest

from scripts.evidence_lab import trial_generators as diagnostic


p = diagnostic.policy
ZERO = dict(gate=0, carry=50, cuts=[0]*9)
KEEP = dict(gate=10000, carry=50, cuts=[0]*9)
ALL = dict(gate=-10001, carry=50, cuts=[-10001]*9)
PROGRAM = dict(seed=ZERO, axis=[-2000, 0]+[0]*9, window=1)


def inputs(*, fail=False):
    histories, materials = {}, {}
    for c in range(1, 7):
        cases = [(-1000, 2000, 2000)]*3 + [(-1000, -2000, -2000)]*12
        blocks = [Counter([case]) for case in cases]
        materials[c] = ([[[case]] for case in cases], blocks)
        for a in (*p.ARMS, "empirical"):
            path, parent = [], ZERO
            for g in range(1, 6):
                i = (g-1)*3
                slot = None if a == "empirical" else f"g{g}-c{c}-"+("shared" if g == 1 else a)
                error = "timeout" if fail and slot == "g2-c1-record" else None
                program = dict(PROGRAM, seed=ALL) if fail and g == 1 else PROGRAM
                row = p.evolve(parent, None if error else program, error, blocks[:i],
                               blocks[i:i+3], control=a == "empirical")
                path.append(dict(row, slot=slot))
                parent = row["after"]
            histories[f"{c}-{a}"] = path
    rows = [dict(topic=i, reviews=[[[5000]+[5000+x]*15 for x in values*3]
                                   for _ in range(6)])
            for i, values in enumerate(([-1000, 2000, 2000], [0, 0, 0]), 1)]
    return dict(histories=histories), materials, rows


class TrialGenerators(unittest.TestCase):
    def test_actual_proposal_is_frozen_and_common_search_uses_first_blocks_only(self):
        ledger, materials, rows = inputs()
        before = deepcopy((ledger, materials, rows))
        out = diagnostic.analyse(ledger, materials, rows)
        self.assertEqual(before, (ledger, materials, rows))
        self.assertEqual(json.loads(json.dumps(out, allow_nan=False)), out)
        self.assertEqual(len(out["slots"]), 78)
        for a in p.ARMS:
            self.assertEqual(out["arms"][a][0], out["arms"]["record"][0])
            self.assertEqual(out["arms"][a][0]["slots"], 6)
        self.assertEqual(out["slots"]["g1-c1-shared"]["actual_step"], 0)
        self.assertEqual(out["slots"]["g1-c1-shared"]["common_step"], 1)
        self.assertEqual(out["slots"]["g2-c1-record"]["actual_step"], 1)
        self.assertEqual(out["slots"]["g3-c1-record"]["actual_step"], 0)
        self.assertEqual(out["slots"]["g3-c1-record"]["common_step"], 1)
        common = dict(ZERO, gate=-2000)
        for g, summary in enumerate(out["arms"]["record"], 1):
            self.assertEqual(summary["opportunities"], 6*2*6*3*90)
            self.assertEqual(summary["loss_pp"]["actual"], summary["loss_pp"]
                             ["common" if g == 2 else "seed"])
            self.assertEqual(summary["loss_pp"]["retained"], summary["loss_pp"]["g0"])
            self.assertEqual(summary["unique_parameters"], 6*5)
            self.assertLess(summary["unique_actions"], summary["unique_parameters"])
        for k, rule in (("seed", ZERO), ("common", common)):
            # Second topic has zero cost. First repeats the same six assignments.
            costs = [sum(p.outcomes(rule, *s)[1]) for s in permutations((-1000, 2000, 2000))]
            self.assertEqual(out["arms"]["record"][0]["loss_pp"][k], sum(costs)/(2*6*200))
        change = out["arms"]["record"][0]["comparisons"]["seed_to_common"]
        self.assertGreater(change["gain_pp"], 0)
        # All six zero-gain orders on topic two change reject to withdraw,
        # without changing final use or incurring a loss.
        self.assertEqual(change["action_changes"], 6*6*3*15*(2+6))
        self.assertEqual(change["trial_changes"], change["action_changes"])
        self.assertEqual(change["continue_changes"], 6*6*3*15*2)
        self.assertEqual(change["nonzero_changes"], 6*6*3*15*2)
        # Later materials cannot change common selections or the stored proposals.
        materials[1][1][3:] = [Counter({(1, 1, 1): 99})]*12
        self.assertEqual(diagnostic.analyse(ledger, materials, rows), out)

    def test_failed_slot_uses_g0_only_in_diagnostic(self):
        ledger, materials, rows = inputs(fail=True)
        item = ledger["histories"]["1-record"][1]
        self.assertEqual(item["after"], ALL)
        result = diagnostic.analyse(ledger, materials, rows)
        failure = result["slots"]["g2-c1-record"]
        self.assertEqual(failure["error"], "timeout")
        self.assertIsNone(failure["common_step"])
        self.assertEqual(len(set(failure["loss_pp"].values())), 1)
        self.assertEqual(failure["unique_actions"], 0)
        self.assertEqual(result["arms"]["record"][1]["failures"], 1)
        self.assertEqual(result["arms"]["record"][1]["slots"], 6)
        self.assertEqual(item["after"], ALL)

    def test_shuffled_labels_can_conflict_with_the_displayed_incumbent(self):
        def event(before, proposal, gains):
            action, costs = p.outcomes(before, *gains)
            return dict(before=before, generator=PROGRAM, proposal=proposal, error=None,
                        gains=gains, action=action, costs=list(costs), search=dict(step=0),
                        during=proposal if gains[0] > before["gate"] else before,
                        after=proposal if action == "accept" else before)

        path = [event(ZERO, KEEP, [1, 5, 3]), event(KEEP, ZERO, [1, -5, 3])]
        observed = [[[(1, 20, 20)]]]*6
        true = diagnostic._exposure("record", 1, path, observed)
        self.assertEqual(true["prior_events"], 2)
        self.assertEqual(true["inconsistent_prompts"], 0)
        self.assertEqual(true["b_action_changes"], 1)
        self.assertEqual(true["c_cost_changes"], 1)
        self.assertEqual(true["changed_cell_prompts"], 1)
        shifted = diagnostic._exposure("shuffled", 1, path, observed)
        self.assertEqual(shifted["xyz_changes"], 2)
        self.assertEqual(shifted["action_changes"], 1)
        self.assertEqual(shifted["successor_changes"], 1)
        self.assertEqual(shifted["inconsistent_steps"], 1)
        self.assertEqual(shifted["incumbent_conflicts"], 1)
        self.assertEqual(shifted["inconsistent_prompts"], 1)
        self.assertEqual(diagnostic._exposure("state", 1, path, observed)["prior_events"], 0)
        first = diagnostic._exposure("shuffled", 1, path[:1], observed[:3])
        self.assertEqual(first["xyz_changes"], 0)
        self.assertEqual(first["inconsistent_prompts"], 0)

    def test_tied_effects_and_invalid_inputs(self):
        ledger, materials, rows = inputs()
        tied = diagnostic._Direct([dict(topic=i, reviews=rows[1]["reviews"]) for i in (1, 2)])
        difference = tied.compare(tied.profile(ZERO), tied.profile(ALL))
        self.assertEqual(difference["action_changes"], tied.n)
        self.assertEqual(difference["nonzero_changes"], 0)
        broken = deepcopy(ledger)
        broken["histories"]["1-record"][2]["search"]["step"] = 1
        with self.assertRaisesRegex(ValueError, "Logged proposal"):
            diagnostic.analyse(broken, materials, rows)
        with self.assertRaises(ValueError):
            diagnostic.analyse(ledger, materials, rows[::-1])
        materials[1][1].pop()
        with self.assertRaisesRegex(ValueError, "15 development"):
            diagnostic.analyse(ledger, materials, rows)
