"""Numerical development fixtures only. No collector, files or model requests."""
from collections import Counter
from copy import deepcopy
import json
import unittest

from scripts.evidence_lab import review_audit as audit, run_review_inheritance as reference


N = 7488
# The nonzero slopes are outside x>0. The review action is fixed across steps.
AVERAGE = dict(seed=[50, 0], direction=[0, 0], regions=[[-10, 0, -20, 20, 0, 1]], window=1)
WITHDRAW = dict(AVERAGE, seed=[50, 10000])


def synthetic(*, c1_final=30):
    triples = ((-20, -20, c1_final), (10, -10, -40), (-10, 10, -50),
               (-20, 10, -20), (-5, -5, -30), (0, 0, 0))
    batches = {}
    for c, outcomes in enumerate(triples, 1):
        batches[c] = [Counter({(10, 0, z): N}) for z in [0]*6 + list(outcomes) + [0]*6]
    paths = {f"{c}-{a}": [] for c in range(1, 7) for a in reference.policy.ARMS}
    usage = {}
    for g in range(1, 6):
        prompts, links = reference.requests(g, paths, batches)
        for slot in prompts:
            failed = slot.startswith("g3-c5-")
            usage[slot] = (dict(error="timeout") if failed else
                           dict(error=None, input_tokens=80, output_tokens=20, total_tokens=100,
                                cached_input_tokens=40, reasoning_output_tokens=10))
        for name, slot in links.items():
            c, arm = name.split("-")
            path, blocks = paths[name], batches[int(c)]
            error = usage[slot]["error"]
            proposal = None if error else WITHDRAW if g == 3 else AVERAGE
            transition = reference.policy.advance(path, arm, proposal, error, blocks[:3*(g-1)],
                                                  blocks[3*(g-1):3*g])
            path.append(dict(transition, slot=slot))
    # Serialize once to break aliases that are not present in archived ledgers.
    return json.loads(json.dumps(dict(usage=usage, histories=paths))), batches


class ReviewAudit(unittest.TestCase):
    def test_third_round_errors_and_realized_feedback(self):
        ledger, batches = synthetic()
        original = deepcopy((ledger, batches))
        out = audit.audit(ledger, batches)
        self.assertEqual(original, (ledger, batches))
        self.assertEqual(json.loads(json.dumps(out, allow_nan=False)), out)
        self.assertEqual(out["panel"]["logical"], 120)
        self.assertEqual(sum(map(len, out["decisions"].values())), 120)
        for arm in reference.policy.ARMS:
            g3 = out["arms"][arm][2]
            self.assertEqual(g3["errors"], dict(false_accept=1, false_reject=1, false_rollback=1))
            self.assertEqual(g3["failures"], 1)
            self.assertEqual(g3["actions"]["accept"]["n"], 2)
            self.assertEqual(g3["actions"]["reject"]["n"], 2)
            self.assertEqual(g3["actions"]["rollback"]["n"], 1)
            self.assertEqual(g3["actions"]["failed"]["tied"], 0)
            self.assertAlmostEqual(g3["saved_c_pp"], -10/600)
            self.assertAlmostEqual(g3["avoidable_c_pp"], 120/600)
            self.assertAlmostEqual(g3["withdrawal_c_pp"], -50/600)
            for action, cost in (("accept", 30), ("reject", 40), ("rollback", 50)):
                self.assertAlmostEqual(g3["actions"][action]["avoidable_c_pp"], cost/600)
            self.assertAlmostEqual(g3["parent_c_pp"]-g3["actual_c_pp"], g3["saved_c_pp"])
            g4, g5 = out["arms"][arm][3:]
            self.assertEqual(g4["previous_failure_paths"], 1)
            self.assertEqual(g5["previous_failure_paths"], 0)
            self.assertEqual(g5["prior_failure_paths"], 1)
            self.assertEqual(g5["exposed_paths"], int(not arm.endswith("_state")))
        # G3 path 3 uses the parent in A and C and a different rule in B.
        cell = ledger["histories"]["3-inherit"][2]["cells"][1]
        self.assertEqual(cell, [3*N, 30*N, 0, -50*N, 2*N, 60*N, 10*N])
        self.assertEqual(ledger["histories"]["1-inherit"][3]["before"], WITHDRAW)
        self.assertEqual(ledger["histories"]["1-reset"][3]["before"], AVERAGE)

    def test_physical_deduplication_and_pairs(self):
        ledger, batches = synthetic()
        out = audit.audit(ledger, batches)
        physical = out["usage"]["physical"]
        self.assertEqual(physical["attempts"], len(ledger["usage"]))
        self.assertEqual(physical["failures"], 2)
        self.assertEqual(physical["tokens"]["total_tokens"],
                         {"known_sum": (len(ledger["usage"])-2)*100, "missing": 2})
        self.assertEqual(out["usage"]["by_generation"][0]["attempts"], 6)
        self.assertEqual(out["usage"]["by_generation"][1]["attempts"], 12)
        paired = out["pairs"]["inherit_vs_reset"]
        self.assertEqual(paired[0]["same_request"], 6)
        self.assertEqual(paired[2]["both_valid"], 5)
        self.assertEqual(paired[2]["both_failed"], 1)
        self.assertIsNone(paired[2]["matched_gain_pp"])
        self.assertEqual(paired[3]["same_parent"], 4)
        self.assertEqual(paired[3]["same_request"], 4)
        state = out["pairs"]["inherit_vs_inherit_state"][2]
        self.assertEqual(state["matched_distinct"], 5)
        self.assertEqual(state["matched_gain_pp"], 0)

    def test_final_outcome_only_changes_postselection_accounting(self):
        a = audit.audit(*synthetic(c1_final=30))
        b = audit.audit(*synthetic(c1_final=-30))
        original, changed = [v["decisions"]["1-inherit"][2] for v in (a, b)]
        self.assertEqual(original["action"], changed["action"])
        self.assertEqual(original["gains"][:2], changed["gains"][:2])
        self.assertEqual(original["avoidable_c"], 30*N)
        self.assertEqual(changed["avoidable_c"], 0)

    def test_independent_fit_windows_overlaps_and_ties(self):
        program = dict(seed=[50, 0], direction=[60, 0],
                       regions=[[10, 10, 0, 0, 3, 1], [0, 20, 0, 0, 2, 1]], window=1)
        # At step zero the two offsets sum to 5. For x=10, y=0 this
        # is exactly a tie, so only a positive step continues.
        positive = audit._compress(Counter({(10, 0, 50): N-2, (0, 10, 50): 2}))
        negative = audit._compress(Counter({(10, 0, -100): N}))
        data = [negative]*3 + [positive]*3
        fit = audit._fit(program, data)
        self.assertEqual(fit["step"], 1)
        self.assertEqual(fit["rule"]["carry"], 100)
        self.assertEqual(fit["scores"], [150*(N-2), 150*(N-2), 0, 150*(N-2), 0])
        self.assertEqual(audit._fit(dict(program, window=2), data)["step"], 0)
        self.assertIsNone(audit._fit(program, [])["scores"])

    def test_reject_tampered_ledger_or_usage(self):
        ledger, batches = synthetic()
        for field, bad in (("action", "accept"), ("cells", [[0]*7]*3),
                           ("gains", [1, 2, 3]), ("before", WITHDRAW),
                           ("retained", WITHDRAW), ("slot", "unlinked")):
            wrong = deepcopy(ledger)
            wrong["histories"]["3-inherit"][2][field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.audit(wrong, batches)
        for field, bad in (("total_tokens", 101), ("cached_input_tokens", 81),
                           ("reasoning_output_tokens", 21), ("output_tokens", True),
                           ("error", "lost")):
            wrong = deepcopy(ledger)
            next(iter(wrong["usage"].values()))[field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.audit(wrong, batches)
        broken = deepcopy(ledger)
        broken["histories"]["1-inherit"][2]["proposal"]["scores"][0] = -1
        with self.assertRaises(ValueError):
            audit.audit(broken, batches)
        broken = deepcopy(ledger)
        broken["histories"]["2-reset"][2]["proposed"]["window"] = 2
        with self.assertRaises(ValueError):
            audit.audit(broken, batches)
        batches[1][-1].clear()
        with self.assertRaises(ValueError):
            audit.audit(ledger, batches)
