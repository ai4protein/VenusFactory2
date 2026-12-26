"""Synthetic checks of allocation, information matching and counterfactual labels."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import unittest

from scripts.evidence_lab import operator_packages as op


def inputs():
    # Within each branch a positive h predicts a beneficial initial-rule switch.
    examples = [(100, 0, 1000, 0), (-100, 0, -1000, 0),
                (100, 1000, 0, -1000), (-100, 1000, 0, 1000),
                (100, 1000, -1000, 1000), (-100, 1000, -1000, -1000)]
    parents = {str(c): {k: [1, 100+c, 1000, 4, 0, 0] for k in op.NAMES} for c in range(1, 13)}
    parents["12"] = dict.fromkeys(op.NAMES)
    rows = []
    for i in range(2304):
        h, x, y, z = examples[i % 6]
        multiplier = 1+(i//6) % 8
        rows.append((h*multiplier, x, y, (multiplier-4)*1000))
    return examples*960, {1: [rows]*15, 2: object()}, parents


def state(prompt):
    return json.loads(prompt.splitlines()[-1])


class MatchedPrompts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = inputs()
        cls.prompts = op.packages(*cls.data)

    def test_all_240_groups_once_with_one_per_year_per_package(self):
        counts = Counter()
        for b in range(15):
            records = [(b, year, index, position) for year in range(4)
                       for index in range(4) for position in range(144)]
            for i in range(4):
                rows = op._package(records, i)
                self.assertEqual(rows, [(b, y, i, p) for y in range(4) for p in range(144)])
                counts.update((t, y, slot) for t, y, slot, p in rows)
        self.assertEqual(len(counts), 240)
        self.assertEqual(set(counts.values()), {144})
        self.assertEqual(set(self.prompts), set(range(1, 61)))
        self.assertEqual(self.prompts, op.packages(*inputs()))
        parents = self.data[2]
        for i, prompts in self.prompts.items():
            self.assertEqual(set(prompts), {"paired", "mixed", "pooled"})
            self.assertEqual(state(prompts["paired"])["parent"], parents[str((i-1) % 12+1)])

    def test_no_condition_metadata_equal_margins_and_exact_label_permutation(self):
        changed = 0
        for i, prompts in self.prompts.items():
            paired, mixed, pooled = [state(prompts[k]) for k in ("paired", "mixed", "pooled")]
            for prompt in prompts.values():
                self.assertTrue(prompt.startswith(op.INSTRUCTION))
                self.assertEqual(set(state(prompt)), {"parent", "strata"})
                for word in ("paired", "mixed", "pooled", "generation", "path", "topic", "slot"):
                    self.assertNotIn(word, prompt.lower())
            self.assertEqual(len(prompts["paired"]), len(prompts["mixed"]))
            self.assertEqual(sum(r["totals"][0] for r in paired["strata"]), 576)
            for a, b, c in zip(*(r["strata"] for r in (paired, mixed, pooled)), strict=True):
                self.assertEqual(set(a), {"branch", "switched", "totals", "bin_n", "bins", "bag"})
                for k in ("branch", "switched", "totals", "bin_n"):
                    self.assertEqual(a[k], b[k])
                    self.assertEqual(a[k], c[k])
                self.assertEqual([v[:4] for v in a["bins"]], [v[:4] for v in b["bins"]])
                self.assertEqual([v[:4] for v in a["bins"]], [v[:4] for v in c["bins"]])
                self.assertTrue(all(v[4] is None for v in c["bins"]))
                self.assertEqual((a["bag"], b["bag"]), ([], []))
                if a["branch"] == "reject":
                    self.assertTrue(all(v[3] is None for v in a["bins"]))
                bundles = [v[4] for v in a["bins"]]
                self.assertEqual(sorted(bundles), c["bag"])
                salt = f"vf-operator-fork-labels-v1|{i}|{a['branch']}|{a['switched']}|"
                order = sorted(range(len(bundles)), key=lambda j: sha256((salt+str(j)).encode("ascii")).digest())
                self.assertEqual([bundles[j] for j in order], [v[4] for v in b["bins"]])
                self.assertTrue(all(v[0]+v[1] <= a["bin_n"] for v in bundles))
                changed += int(a["bins"] != b["bins"])
        self.assertGreater(changed, 0)

    def test_diagnoses_undo_of_parent_changes_and_strict_original_review(self):
        adaptation, _, parents = self.data
        cases = [(100, -1000, 1000, -2000), (-100, 0, 1000, -3000),
                 (100, 1000, 0, -1000), (-100, 1000, 0, -2000),
                 (100, 1000, -1000, 3000), (-100, 1000, -1000, 0)]
        fitted = op.policy.fit(parents["1"], op.policy.gains(adaptation))
        strata = op._strata(cases, fitted)
        self.assertEqual(strata["reject", 1], [(0, 100, -1000, None, -1000)])
        self.assertEqual(strata["reject", 0], [(1, -100, 0, None, -2000)])
        self.assertEqual(strata["accept", 1][0][-1], -1000)
        self.assertEqual(strata["accept", 0][0][-1], 2000)
        self.assertEqual(strata["rollback", 1][0][-1], -3000)
        self.assertEqual(strata["rollback", 0][0][-1], 0)
        self.assertTrue(all(r["switched"] == 0 for r in state(self.prompts[12]["paired"])["strata"]))

    def test_remainder_small_strata_and_hash_ties_are_outcome_blind(self):
        rows = [(i, i//7, i//5, None, i*100) for i in range(23)]
        checks = op._summaries(8, "reject", 0, rows)
        actual = checks["paired"]
        self.assertEqual(actual["totals"], [23, 22, 0, 25300, 0])
        self.assertEqual(actual["bin_n"], 4)
        order = sorted(rows, key=lambda row: sha256(f"vf-operator-fork-rows-v1|8|reject|0|{row[0]}".encode()).digest())
        keep = sorted(order[:20], key=lambda r: (r[1], r[2]))
        for j, row in enumerate(actual["bins"]):
            group = keep[j*4:j*4+4]
            self.assertEqual(row[:4], [group[0][1], group[-1][1], sorted(r[2] for r in group)[1], None])
            self.assertEqual(row[-1][2], sum(r[4] for r in group))
        inverted = op._summaries(8, "reject", 0, [(*r[:4], -r[4]) for r in rows])
        for arm, summary in checks.items():
            self.assertEqual([v[:4] for v in summary["bins"]], [v[:4] for v in inverted[arm]["bins"]])
        small = op._summaries(8, "reject", 0, rows[:19])
        for summary in small.values():
            self.assertEqual((summary["bin_n"], summary["bins"], summary["bag"]), (0, [], []))
            self.assertEqual(summary["totals"][0], 19)

    def test_malformed_or_extra_parent_fields_never_enter_prompts(self):
        adaptation, blocks, parents = self.data
        for invalid in (dict(parents["1"], id=42), dict(parents["1"], reject=[16, 25, 1000, 2, 0, 0]),
                        dict(parents["1"], accept=None), dict(parents["1"], rollback=[1, 25, 1000, 2, 0, True])):
            with self.assertRaises(ValueError):
                op.packages(adaptation, blocks, {**parents, "1": invalid})
        incomplete = deepcopy(parents)
        del incomplete["12"]
        for a, b, p in ((adaptation, blocks, incomplete), (adaptation[:-1], blocks, parents),
                        (adaptation, {1: blocks[1][:-1]}, parents)):
            with self.assertRaises(ValueError):
                op.packages(a, b, p)


if __name__ == "__main__":
    unittest.main()
