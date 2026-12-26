"""Fabricated cross-chain archives and exact checks for the independent point audit."""
from copy import deepcopy
from itertools import permutations, product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.evidence_lab import check_trial_learning as audit


START = dict(gate=0, carry=50, cuts=[0]*9)
ALWAYS = dict(gate=-10001, carry=50, cuts=[-10001]*9)


def fixture():
    paths = {}
    for c in range(1, 7):
        for arm in ("record", "shuffled", "state", "empirical"):
            path = []
            for g in range(1, 6):
                tag = "shared" if g == 1 else arm
                slot = None if arm == "empirical" else f"g{g}-c{c}-{tag}"
                failed = slot == "g1-c1-shared"
                path.append(dict(slot=slot, before=START, after=START,
                                 proposal=None if failed else ALWAYS, error="timeout" if failed else None))
            paths[f"{c}-{arm}"] = path
    return paths


def panel():
    # Every rival loses uniformly within a review. Across the six reviews,
    # the mean loss of permanent replacement is 1 pp and 2 pp respectively.
    return [dict(topic=t, reviews=[[[5000]+[5000-t*k]*15 for _ in range(9)]
                                  for k in (50, 50, 100, 100, 150, 150)]) for t in (1, 2)]


def write(path, value):
    path.write_text(json.dumps(value), encoding="utf8")


def archive(base):
    base.mkdir(parents=True)
    write(base/"panel.json", dict(rows=panel()))
    write(base/"decisions.json", dict(histories=fixture()))
    # All proposals are declined. Every retained rule and every control other
    # than trial_all has zero loss on these adverse comparisons.
    primary, direct = {}, {}
    for c in range(1, 7):
        for arm in ("record", "shuffled", "state", "empirical", "zero", "keep", "trial_all"):
            weight = (65 if c == 1 else 64)/65
            tag = f"{c}-{arm}"
            direct[tag] = [[1., 2.] if arm == "trial_all" else [0., 0.] for _ in range(6)]
            primary[tag] = [[x*weight for x in line] for line in direct[tag]]
    contrasts = {k: dict(pp=0., interval=[]) for k in (
        "end_shuffled", "end_state", "end_empirical", "end_zero", "end_g1",
        "accel_state", "accel_shuffled", "direct_zero")}
    results = dict(primary=primary, direct=direct, statistics=dict(contrasts=contrasts))
    write(base/"results.json", results)
    return results


class PointAudit(unittest.TestCase):
    def test_exact_role_costs(self):
        values = list(product((-7, 0, 13), repeat=3))+[(5, 5, -2)]*3
        rules = [(2, 77, (1, 0, 2, 4, -2, 3, 5, -6, 10)), *audit.FIXED.values()]
        measured = audit.loss_totals(values, rules)
        for gate, carry, cuts in rules:
            expected = 0
            for triple in values:
                for x, y, z in permutations(triple):
                    cell = 4+3*((x > 0)-(x < 0))+(y > 0)-(y < 0)
                    trial = x > gate
                    accepted = trial and carry*x+(100-carry)*y > 100*cuts[cell]
                    expected += max(0, -y if trial else y)+max(0, -z if accepted else z)
            self.assertEqual(measured[gate, carry, cuts], expected)

    def test_boundaries(self):
        # All six assignments tie. The first comparison must be strict,
        # as must the continuation cutoff. One continuation failure costs 7.
        first = (7, 50, (0,)*9)
        second = (6, 50, (7,)*9)
        total = audit.loss_totals([(7, 7, 7)], [first, second, audit.ZERO])
        self.assertEqual(total, {first: 84, second: 42, audit.ZERO: 0})

    def test_round_the_paired_difference_once(self):
        old, new = audit.ZERO, audit.FIXED["trial_all"]
        periods = [{old: 180, new: 90}, {old: 360, new: 90}, {old: 90, new: 540}]
        offers = [(old, new), (new, old), (old, old)]
        self.assertEqual(audit.gains(periods, offers), [(0, 2, -2), (0, -2, 2), (0, 0, 0)])

    def test_cross_chain_slots(self):
        paths = fixture()
        paths["3-state"][4]["proposal"] = dict(START, gate=333)
        _, offers, errors = audit.histories(paths)
        self.assertEqual(errors, {"g1-c1-shared": "timeout"})
        for c, selected in offers.items():
            self.assertEqual(len(selected), 65)
            self.assertEqual(sum(a == b for a, b in selected), int(c != 1))
            self.assertEqual(sum(b[0] == 333 for a, b in selected), int(c != 3))
        self.assertEqual(offers[1][25][1][0], 333)

    def test_reject_unpaired_paths(self):
        for tag, g, changes in (
                ("2-state", 0, dict(proposal=START)), ("1-record", 0, dict(error=None)),
                ("1-empirical", 0, dict(slot="fake")), ("2-state", 4, dict(slot="g5-c1-state")),
                ("2-state", 1, dict(before=ALWAYS)), ("2-record", 2, dict(proposal=dict(START, carry=False)))):
            paths = fixture()
            paths[tag][g].update(changes)
            with self.subTest(tag=tag, g=g), self.assertRaises(ValueError):
                audit.histories(paths)

    def test_panel_shape(self):
        keys, offers, _ = audit.histories(fixture())
        rows = panel()
        changed = deepcopy(rows)
        changed[0]["topic"] = 2
        with self.assertRaisesRegex(ValueError, "order"):
            audit.reconstruct(changed, keys, offers)
        for level in range(3):
            changed = deepcopy(rows)
            data = changed[0]["reviews"]
            for _ in range(level):
                data = data[0]
            data.pop()
            with self.assertRaises(ValueError):
                audit.reconstruct(changed, keys, offers)
        rows[0]["reviews"][0][0][0] = True
        with self.assertRaisesRegex(ValueError, "Pool scores"):
            audit.reconstruct(rows, keys, offers)

    def test_contrast_directions(self):
        # The shifted values verify equal weighting across both paths and topics.
        series = dict(record=[3, 8, 4, 7, 6, 4], state=[0, 8, 7, 6, 5, 5],
                      shuffled=[0, 8, 1, 9, 1, 6], zero=[1]*6, empirical=[3]*6)
        primary = {f"{c}-{a}": [[x+c, x+1] for x in seq] for c in range(1, 7) for a, seq in series.items()}
        direct = deepcopy(primary)
        direct["1-zero"][5][0] += 12
        expected = dict(end_shuffled=2, end_state=1, end_empirical=-1, end_zero=-3, end_g1=4,
                        accel_state=3, accel_shuffled=-2, direct_zero=-2)
        self.assertEqual(audit.estimates(primary, direct), expected)

    def test_full_archive_and_tampering(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            base = root/audit.STUDY
            results = archive(base)
            report = audit.verify(root)
            self.assertEqual(report["verified_losses"], 2*42*6*2)
            self.assertEqual(report["failed_slots"], {"g1-c1-shared": "timeout"})
            self.assertEqual(len(report["estimates"]), 8)
            self.assertLess(report["max_abs_error"], 1e-10)
            for key in ("primary", "direct", "statistics"):
                altered = deepcopy(results)
                if key == "statistics":
                    altered[key]["contrasts"]["accel_state"]["pp"] = 0.2
                else:
                    altered[key]["3-trial_all"][4][1] = 0.2
                write(base/"results.json", altered)
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, "differs"):
                    audit.verify(root)


if __name__ == "__main__":
    unittest.main()
