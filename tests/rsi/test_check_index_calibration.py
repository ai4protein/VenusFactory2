"""Synthetic held-out index tasks with analytically known transfer errors."""
from copy import deepcopy
import json
from math import sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.evidence_lab import check_index_calibration as audit


ZERO = dict(gate=0, carry=50, cuts=[0]*9)
USE = dict(gate=-10001, carry=50, cuts=[-10001]*9)
REFUSE = dict(gate=10000, carry=50, cuts=[0]*9)
PROGRAM = dict(seed=USE, axis=[10000]+[0]*10, window=4)


def donors():
    paths = {}
    for c in range(1, 7):
        for arm in ("record", "shuffled", "state", "empirical"):
            events = []
            for g in range(1, 6):
                suffix = "shared" if g == 1 else arm
                slot = f"g{g}-c{c}-{suffix}" if arm != "empirical" else None
                error = "timeout" if slot == "g1-c1-shared" else None
                proposal = USE if c <= 3 else REFUSE
                events.append(dict(slot=slot, before=ZERO, after=ZERO, error=error,
                                   proposal=None if error else proposal))
            paths[f"{c}-{arm}"] = events
    return paths


def population():
    paths = {}
    for c in range(1, 7):
        for name in ("active", "state", "frozen", "empirical"):
            path = [dict(after=ZERO, retained=None) for _ in range(5)]
            if name == "active":
                path[4] = dict(after=ZERO, retained=PROGRAM)
            paths[f"{c}-{name}"] = path
    return paths


def row(topic, delta):
    return dict(topic=topic, reviews=[[[5000]+[5000+delta]*15 for _ in range(9)] for _ in range(6)])


def panel():
    # The omitted group is deliberately informative.
    return dict(rows=[row(i, 1000 if i % 2 else -2000) for i in range(1, 62)],
                strict=[row(i, 0) for i in range(1, 61)] + [row(61, 2000)])


def reference(broad):
    # Left suppliers move from zero loss to unconditional use, right suppliers
    # move to refusal. One of 39 left offers failed. The reference is perfect
    # on both document groups. Direct calibration on the positive group keeps
    # unconditional use, incurring one bad direction out of four. Training
    # on negative substitutions instead moves the gate above every loss.
    direct = 20*38/39/4 if broad else 0.
    unconditional = direct + (10/4 if broad else 0.)
    losses = {}
    for method in audit.METHODS:
        sequence = [0.]*6
        if method == "trial_all":
            sequence = [unconditional]*6
        if method == "active_direct":
            sequence[5] = direct
        losses[method] = {str(c): [[value]*30 for value in sequence] for c in range(1, 7)}
    estimates = dict.fromkeys(audit.COMPARISONS, 0.)
    estimates.update(trial_all=unconditional, active_direct=direct)
    stats = dict(adequate_support=False, contrasts={k: dict(pp=x, adjusted=[x, x])
                                                   for k, x in estimates.items()})
    training = {k: dict(opportunities=30*4*1404) for k in ("meta", "direct")}
    details = dict(donor_folds=[[1, 2, 3], [4, 5, 6]], opportunities_per_direction=1404, training=training)
    by_group = []
    for topic in range(1, 61):
        harmful = (39 if topic % 2 else 38)*36 if broad else 0
        by_group.append(dict(topic=topic, positive=False, negative=broad, both=False,
                             all_tie=not broad, positive_count=0, negative_count=harmful,
                             zero_count=2808-harmful))
    support = dict(pairs=30, groups=60, omitted=1, positive=0, negative=60 if broad else 0,
                   both=0, all_tie=0 if broad else 60, by_group=by_group)
    return dict(losses=losses, statistics=stats, details=details, support=support)


def save(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(contents), encoding="utf8")


class IndexAudit(unittest.TestCase):
    def setUp(self):
        self.bank, self.failures = audit.suppliers(donors())
        self.states = audit.inherited.checkpoints(population())
        self.choices = {key: x for key, (x, _) in self.states.items()}

    def test_supplier_identity_failures_and_repeats(self):
        left, right = self.bank
        self.assertEqual(self.failures, {"g1-c1-shared": "timeout"})
        self.assertEqual(len(left), len(right))
        self.assertEqual(len(left), 39)
        self.assertEqual(sum(a == b for a, b in left), 1)
        self.assertEqual([b[0] for a, b in left].count(-10001), 38)
        self.assertEqual([b[0] for a, b in right], [10000]*39)
        altered = donors()
        altered["1-state"][0].update(proposal=USE, error=None)
        with self.assertRaisesRegex(ValueError, "Shared"):
            audit.suppliers(altered)
        altered = donors()
        altered["5-record"][1]["slot"] = "g2-c3-record"
        with self.assertRaisesRegex(ValueError, "slot"):
            audit.suppliers(altered)

    def test_direct_columns_1_to_13_inner_all_fifteen(self):
        group = row(1, 0)
        for query in group["reviews"]:
            for pool in query:
                pool[1], pool[13], pool[14], pool[15] = 6000, 7000, 8000, 9000
        block = audit.block(group, self.bank)
        self.assertEqual(block.direct.count((1000,)*3), 18)
        self.assertEqual(block.direct.count((2000,)*3), 18)
        self.assertEqual(block.direct.count((0,)*3), 11*18)
        self.assertEqual(set(block.offers[1]), {(-667,)*3})
        self.assertEqual(set(block.offers[0]), {(0,)*3})
        for stream in (block.direct, *block.offers):
            self.assertEqual(6*len(stream), 1404)
        signs = audit.sign_support(block)
        self.assertEqual((signs["negative_count"], signs["zero_count"]), (1404, 1404))
        with self.assertRaisesRegex(ValueError, "Supplier"):
            audit.block(group, (self.bank[0][:-1], self.bank[1]))

    def test_held_out_suppliers_and_groups_change_together(self):
        a, b = [audit.block(row(i, -2000), self.bank) for i in (1, 2)]
        # Only a different donor fold causes unconditional use to be tested
        # against the adverse left donors in this pair of identical groups.
        result = audit.pair(a, b, self.choices)
        for c in range(1, 7):
            self.assertAlmostEqual(result["active_meta", c, 5], 10*38/39)
            self.assertEqual(result["active_direct", c, 5], 0)
            self.assertEqual(result["active_meta", c, 4], 0)
        a = audit.block(row(1, 1000), self.bank)
        result = audit.pair(a, b, self.choices)
        self.assertEqual(result["active_meta", 4, 5], 0)
        self.assertAlmostEqual(result["active_direct", 4, 5], 5*38/39)
        self.assertAlmostEqual(result["trial_all", 6, 1], 5*38/39+2.5)
        with self.assertRaisesRegex(ValueError, "pair"):
            audit.pair(b, a, self.choices)

    def test_matching_gate_without_withdrawal_and_isolated_chains(self):
        group = audit.block(row(1, 1000), self.bank)
        states = population()
        states["3-active"][-1]["retained"] = dict(seed=dict(ZERO, gate=-800, carry=25),
                                                  axis=[100]+[0]*10, window=1)
        choices = {k: x for k, (x, _) in audit.inherited.checkpoints(states).items()}
        chosen = audit.select(group, 0, choices)
        self.assertEqual(chosen["active_meta", 3, 5], (-800, 25, (0,)*9))
        self.assertEqual(chosen["active_no_withdraw", 3, 5], (-800, 25, (-10001,)*9))
        self.assertEqual(chosen["active_meta", 4, 5], (-10001, 50, (-10001,)*9))
        self.assertEqual(chosen["active_meta", 3, 1], audit.points.ZERO)
        # A closed gate must still prohibit a trial after withdrawal is disabled.
        self.assertEqual(chosen["active_no_withdraw", 3, 1][0], 0)

    def test_empirical_training_types_separate_even_at_g0(self):
        group = row(1, 0)
        for query in group["reviews"]:
            for j, pool in enumerate(query):
                pool[1:] = [6000 if j % 3 == 0 else 2000]*15
        block = audit.block(group, self.bank)
        with patch.object(audit.ledger, "empirical", wraps=audit.ledger.empirical) as empirical:
            selected = audit.select(block, 0, self.choices)
            self.assertEqual(empirical.call_count, 2)
            histograms = [args.args[0][0] for args in empirical.call_args_list]
            self.assertNotEqual(*histograms)
            self.assertEqual([sum(h.values()) for h in histograms], [1404, 1404])
        self.assertNotEqual(selected["empirical_direct", 5, 0], audit.points.ZERO)
        self.assertEqual(selected["empirical_meta", 5, 0], selected["empirical_meta", 2, 5])

    def test_margin_and_g1_contrast(self):
        table = reference(False)["losses"]
        for c in range(1, 7):
            table["active_meta"][str(c)][1] = [c+j for j in range(30)]
            table["active_meta"][str(c)][5] = [1]*30
        estimates = audit.contrasts(table)
        self.assertEqual(estimates["active_g1"]["pp"], 17.)
        self.assertEqual(estimates["zero"]["pp"], -1.)
        radius = sqrt((7+31)/12)*4.5257162586536355
        for actual, target in zip(estimates["active_g1"]["adjusted"], (17-radius, 17+radius)):
            self.assertAlmostEqual(actual, target, places=10)
        with self.assertRaisesRegex(ValueError, "30"):
            audit.reconstruct(panel()["rows"][:59], self.states, self.bank)

    def test_two_endpoints_archive_and_tampering(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            base = root/audit.STUDY
            save(base/"panel.json", panel())
            save(root/audit.points.STUDY/"decisions.json", dict(histories=donors()))
            save(root/audit.inherited.STUDY/"decisions.json", dict(histories=population()))
            results = dict(rows=reference(True), strict=reference(False))
            save(base/"results.json", results)
            report = audit.verify(root)
            self.assertEqual(report["pairs"], 30)
            self.assertEqual(report["directions_per_endpoint"], 120)
            self.assertEqual(report["unpaired_groups"], 1)
            self.assertEqual(report["verified_cells"], 25920)
            self.assertEqual(report["verified_intervals"], 16)
            self.assertEqual(report["support"]["rows"]["negative"], 60)
            self.assertEqual(report["support"]["strict"]["all_tie"], 60)
            self.assertLess(report["max_abs_error"], 1e-10)
            for item in ("losses", "adjusted", "opportunities", "negative_count"):
                changed = deepcopy(results)
                if item == "losses":
                    changed["rows"]["losses"]["active_direct"]["3"][5][0] = 0.
                elif item == "adjusted":
                    changed["strict"]["statistics"]["contrasts"]["zero"]["adjusted"][0] = 2.
                elif item == "opportunities":
                    changed["rows"]["details"]["training"]["meta"]["opportunities"] -= 1
                else:
                    changed["rows"]["support"]["by_group"][1]["negative_count"] += 1
                save(base/"results.json", changed)
                with self.subTest(item=item), self.assertRaisesRegex(ValueError, item):
                    audit.verify(root)


if __name__ == "__main__":
    unittest.main()
