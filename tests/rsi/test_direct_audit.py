"""Cross-check the independent development audit on a simulated five-round ledger."""
from collections import Counter
from copy import deepcopy
import json
import unittest

from scripts.evidence_lab import direct_audit as audit, run_direct_review as run


def block(score):
    return Counter({(0, 0, score, score): 1152})


def simulate(mixed=False):
    histories = {f"{c}-{a}": [] for c in range(1, 7) for a in run.policy.ARMS}
    batches, usage = {}, {}
    for c, abc in enumerate(((0, 1000, 1000), (1000, 1000, -1000), (1000, -1000, 1000),
                             (1000, 1000, 1000), (0, 0, 0), (0, 0, 0)), 1):
        batches[c] = [block(0)]*3+[block(v) for v in abc]+[block(1000)]*9
        if c == 5:
            batches[c][5] = Counter({(0, 0, 0, 1000): 1, (0, 0, 0, 0): 1151})
        if mixed:
            batches[c] = [Counter({(-500, 0, 1000, -1000): 200, (300, 0, -1000, 1000): 300,
                                   (400, -1000, 5000, 5000): 177, (-100, 1000, -2000, 2000): 300,
                                   (0, 1000, 1000, 1000 if i % 2 else -1000): 175})
                          for i in range(15)]
    for g in range(1, 6):
        _, links = run.requests(g, histories, batches)
        for label, slot in links.items():
            c, arm = label.split("-")
            chain = int(c)
            failed = (chain, g) in ((6, 1), (4, 2))
            offered = dict(seed=[0, 0 if g == 1 else -1, 0, 100, 0, -100, 0],
                           axis=[1, 0, 0, 0, 0, 0, 0], judge=[0, 50, 0] if g == 1 else [-50, 100, -10])
            if mixed:
                offered["axis"] = [1100, -750, 250, -60, 350, 150, -500]
            error = "transport_exception" if failed else None
            usage[slot] = (dict(error=error, input_tokens=None, output_tokens=None, total_tokens=None)
                           if failed else dict(error=None, input_tokens=7, output_tokens=3,
                                               total_tokens=10, cached_input_tokens=2, reasoning_output_tokens=1))
            start = 3*(g-1)
            event = run.policy.advance(histories[label], arm, None if failed else offered, error,
                                       batches[chain][:start], batches[chain][start:start+3])
            histories[label].append(dict(event, slot=slot))
    return dict(histories=histories, usage=usage), batches


class IndependentAudit(unittest.TestCase):
    def test_error_cases_tiny_effect_and_cost_units(self):
        ledger, batches = simulate()
        result = audit.audit(ledger, batches)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        second = result["arms"]["learn"][1]
        self.assertEqual(second["errors"], dict(false_accept=1, false_reject=1, false_rollback=1))
        self.assertEqual(second["errors_unrounded"]["false_reject"], 2)
        self.assertEqual(second["rounded_c_to_zero"], 1)
        self.assertEqual(second["actions"]["failed"]["n"], 1)
        self.assertEqual(second["actions"]["rollback"]["avoidable_c_pp"], 10/6)
        self.assertEqual(second["actions"]["rollback"]["avoidable_bc_pp"], 10/6)
        self.assertEqual(second["actions"]["accept"]["saved_c_pp"], -10/6)
        self.assertEqual(second["actions"]["accept"]["saved_bc_pp"], 0)
        self.assertEqual(second["actions"]["reject"]["avoidable_c_rounded_pp"], 10/6)
        self.assertGreater(second["actions"]["reject"]["avoidable_c_pp"], 10/6)
        self.assertEqual(second["inner"]["comparisons"], 1152*3*6)
        self.assertEqual(second["inner"]["loss_c_pp"], (4*2304000+1000)/(6*230400))
        self.assertEqual(result["decisions"]["4-learn"][1]["selection_error"], None)
        self.assertEqual(result["arms"]["learn"][2]["exposed_paths"], 2)
        self.assertEqual(result["arms"]["state"][2]["exposed_paths"], 0)
        self.assertEqual(result["arms"]["state"][2]["prior_failure_paths"], 2)

    def test_revisits_distinguish_later_judges_from_current_candidates(self):
        result = audit.audit(*simulate())
        revisits = result["revisits"]
        case = revisits["1-learn"][0]
        self.assertEqual((case["generation"], case["error"]), (2, "false_reject"))
        self.assertEqual(len(case["later"]), 3)
        first, second, last = case["later"]
        self.assertFalse(first["parent"]["changed"])
        self.assertTrue(first["retained"]["corrected"])
        self.assertEqual(second["parent"]["action"], "accept")
        self.assertEqual(last["parent"]["c_gain_pp"], 10)
        self.assertEqual(last["parent"]["bc_gain_pp"], 10)
        # Fixing the final choice can still leave the cost of a harmful trial.
        changed = revisits["3-learn"][0]["later"][0]["retained"]
        self.assertEqual((changed["c_gain_pp"], changed["bc_gain_pp"]), (10, 5))
        self.assertFalse(revisits["2-learn"][0]["later"][0]["retained"]["corrected"])
        self.assertTrue(revisits["1-reset"][0]["later"][0]["retained"]["corrected"])
        self.assertFalse(revisits["1-reset"][0]["later"][1]["parent"]["corrected"])
        self.assertFalse(revisits["1-fixed"][0]["later"][0]["retained"]["corrected"])
        self.assertFalse(revisits["5-learn"])

    def test_physical_deduplication_and_missing_token_counts(self):
        ledger, batches = simulate()
        result = audit.audit(ledger, batches)
        n = len(ledger["usage"])
        physical, logical = (result["usage"][k] for k in ("physical", "logical"))
        self.assertEqual(physical["attempts"], n)
        self.assertLess(n, 120)
        self.assertEqual(physical["failures"], 3)
        self.assertEqual(logical["attempts"], 120)
        self.assertEqual(logical["failures"], 8)
        self.assertEqual(logical["tokens"]["total_tokens"], dict(known_sum=1120, missing=8))
        self.assertEqual(physical["tokens"]["total_tokens"], dict(known_sum=(n-3)*10, missing=3))
        self.assertEqual(result["usage"]["by_generation"][0]["attempts"], 6)
        self.assertEqual(sum(g["attempts"] for g in result["usage"]["by_generation"]), n)

    def test_nonzero_search_step_costs_reconcile(self):
        ledger, batches = simulate(mixed=True)
        output = audit.audit(ledger, batches)
        self.assertTrue(any(e["incumbent"]["step"] != 0 for path in ledger["histories"].values() for e in path))
        for name, events in ledger["histories"].items():
            for index, event in enumerate(events):
                totals = output["decisions"][name][index]
                self.assertEqual(totals["actual"], sum(sum(r[3:8]) for r in event["cells"]))
                old = event["incumbent"]["rule"]
                new = event["proposal"]["rule"] if event["proposal"] else old
                chosen = new if event["action"] in ("initialize", "accept") else old
                block_c = batches[int(name[0])][3*index+2]
                self.assertEqual(totals["actual_c"], run.policy.loss(chosen, block_c))

    def test_tampered_decision_schedule_and_program_rejected(self):
        ledger, batches = simulate()
        for key, bad in (("action", "reject"), ("retained", {}), ("before", {}), ("gains", [0]*3),
                         ("deltas", [0]*3), ("cells", []), ("incumbent", {}), ("slot", "fake"),
                         ("proposal", {}), ("error", "fake"), ("proposed", {})):
            changed = deepcopy(ledger)
            changed["histories"]["3-learn"][1][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit.audit(changed, batches)
        changed = deepcopy(ledger)
        changed["histories"]["1-reset"][0]["proposed"]["seed"][0] = False
        with self.assertRaisesRegex(ValueError, "Invalid seed"):
            audit.audit(changed, batches)
        batches[1][0] = Counter({(0, 0, 0, 0): 1151})
        with self.assertRaisesRegex(ValueError, "Incorrect batch"):
            audit.audit(ledger, batches)

    def test_usage_corruption_and_missing_history(self):
        ledger, batches = simulate()
        slot = ledger["histories"]["1-learn"][0]["slot"]
        for fields in (dict(input_tokens=True), dict(cached_input_tokens=8), dict(total_tokens=11),
                       dict(reasoning_output_tokens=4), dict(error="transport_exception")):
            changed = deepcopy(ledger)
            changed["usage"][slot].update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                audit.audit(changed, batches)
        del ledger["usage"][slot]
        with self.assertRaisesRegex(ValueError, "coverage"):
            audit.audit(ledger, batches)
        ledger["histories"]["1-state"].pop()
        with self.assertRaisesRegex(ValueError, "History shape"):
            audit.audit(ledger, batches)


if __name__ == "__main__":
    unittest.main()
