"""Synthetic archives with hand-computed transfer and interval targets."""
from copy import deepcopy
import json
from math import sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.evidence_lab import check_inheritance_transfer as audit


START = dict(gate=0, carry=50, cuts=[0]*9)
ALWAYS = dict(gate=-10001, carry=50, cuts=[-10001]*9)
GENERATOR = dict(seed=ALWAYS, axis=[10000]+[0]*10, window=1)


def donors():
    records = {}
    for c in range(1, 7):
        for arm in ("record", "shuffled", "state", "empirical"):
            path = []
            for g in range(1, 6):
                name = "shared" if g == 1 else arm
                slot = None if arm == "empirical" else f"g{g}-c{c}-{name}"
                failed = slot == "g1-c3-shared"
                path.append(dict(slot=slot, before=START, after=START,
                                 proposal=None if failed else ALWAYS, error="timeout" if failed else None))
            records[f"{c}-{arm}"] = path
    return records


def histories():
    data = {}
    for c in range(1, 7):
        for arm in ("active", "frozen", "state", "empirical"):
            path = [dict(after=START, retained=None) for _ in range(5)]
            if arm == "active":
                path[-1] = dict(after=dict(ALWAYS, gate=9999), retained=GENERATOR)
            data[f"{c}-{arm}"] = path
    return data


def group(delta):
    return [[[5000]+[5000+delta]*15 for _ in range(9)] for _ in range(6)]


def panel(n=60):
    return [dict(topic=i, reviews=group(100 if i % 2 else -200)) for i in range(1, n+1)]


def reference():
    # Positive calibration selects the always-trial seed, which loses 2 pp on
    # negative test data. In the reverse direction gate -1 wins the calibration
    # and has no loss on the positive group. Only 77 of 78 offers are nonzero.
    tables = {}
    effect = dict(primary=77/78, direct=1., adaptation=0., unadapted=.5)
    for metric, value in effect.items():
        tables[metric] = {f"{c}-{arm}": [[value if arm == "active" and g == 5 else 0.]*30
                                        for g in range(6)] for arm in audit.ARMS for c in range(1, 7)}
    estimates = {f"{metric}_{arm}": -effect[metric] for metric in ("primary", "direct")
                 for arm in ("frozen", "state", "empirical", "zero")}
    estimates.update(direct_g1=-1., adaptation_g1=0., adaptation_state=0., adaptation_frozen=0.)
    return dict(tables=tables, statistics=dict(contrasts={k: dict(pp=v, adjusted=[v, v])
                                                         for k, v in estimates.items()}))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf8")


class Transfer(unittest.TestCase):
    def test_all_donors_including_failure_and_duplicates(self):
        paths = donors()
        bank, failed = audit.bank(paths)
        self.assertEqual(failed, {"g1-c3-shared": "timeout"})
        self.assertEqual(len(bank), 78)
        self.assertEqual(sum(x == y for x, y in bank), 1)
        self.assertEqual(len(set(bank)), 2)
        paths["1-state"][0]["proposal"] = START
        with self.assertRaisesRegex(ValueError, "Shared"):
            audit.bank(paths)
        paths = donors()
        paths["4-record"].pop()
        with self.assertRaisesRegex(ValueError, "length"):
            audit.bank(paths)

    def test_candidates_and_single_block(self):
        expected = audit.search(GENERATOR)
        self.assertEqual([k[0] for k in expected], [-10001, -10001, -1, -10001, 9999])
        self.assertEqual(expected, audit.search(dict(GENERATOR, window=4)))
        self.assertEqual(audit.search(None), (audit.ZERO,))
        states = audit.checkpoints(histories())
        key = ("1-active", 5)
        self.assertEqual(audit.calibrate(group(100), states)[key][0], -10001)
        self.assertEqual(audit.calibrate(group(-200), states)[key][0], -1)
        for alt in (dict(window=True), dict(axis=[0]*11), dict(axis=[0, 101]+[0]*9)):
            with self.assertRaises(ValueError):
                audit.search(dict(GENERATOR, **alt))

    def test_direction_and_seed_loss(self):
        states = audit.checkpoints(histories())
        offers, _ = audit.bank(donors())
        a, b = group(100), group(-200)
        slot = ("3-active", 5)
        forward = audit.direction(a, b, states, offers)
        reverse = audit.direction(b, a, states, offers)
        self.assertEqual(forward[slot], (6*77*6*400, 1620*400, 0, 0))
        self.assertEqual(reverse[slot], (0, 0, 0, 1620*200))
        # The seed would have incurred 2 pp. Recalibration avoids this loss.
        calibrated = audit.direction(group(-50), b, states, offers)
        self.assertEqual(calibrated[slot], (0, 0, 1620*400, 0))
        with self.assertRaisesRegex(ValueError, "78 donors"):
            audit.direction(a, b, states, offers[:-1])

    def test_empirical_fitted_even_at_initial_checkpoint(self):
        mixed = group(0)
        for review in mixed:
            for i, pool in enumerate(review):
                pool[1:] = [5000+(100 if i % 3 == 0 else -500)]*15
        states = audit.checkpoints(histories())
        chosen = audit.calibrate(mixed, states)
        self.assertNotEqual(chosen["2-empirical", 0], audit.ZERO)
        self.assertEqual(chosen["2-empirical", 0], chosen["2-empirical", 5])
        self.assertEqual(chosen["2-active", 0], audit.ZERO)
        self.assertEqual(chosen["2-zero", 5], audit.ZERO)

    def test_panel_eligibility(self):
        with self.assertRaisesRegex(ValueError, "30"):
            audit.validate(panel(59))
        rows = panel(61)
        rows[-1]["reviews"][0][0][0] = False
        with self.assertRaisesRegex(ValueError, "pool scores"):
            audit.validate(rows)
        rows = panel()
        rows[0], rows[1] = rows[1], rows[0]
        with self.assertRaisesRegex(ValueError, "order"):
            audit.validate(rows)

    def test_nonzero_interval_and_double_difference(self):
        rows = reference()["tables"]
        for c in range(1, 7):
            rows["adaptation"][f"{c}-active"][1] = [-4.]*30
            rows["adaptation"][f"{c}-active"][5] = [float(c+j-18) for j in range(30)]
            rows["adaptation"][f"{c}-state"][1] = [3.]*30
            rows["adaptation"][f"{c}-state"][5] = [4.]*30
        estimates = audit.contrasts(rows)
        self.assertEqual(estimates["adaptation_g1"]["pp"], 4.)
        self.assertEqual(estimates["adaptation_state"]["pp"], 3.)
        self.assertAlmostEqual(audit.critical_t(), 4.98252836214068, places=11)
        width = sqrt(38/12)*4.98252836214068
        self.assertAlmostEqual(estimates["adaptation_state"]["adjusted"][0], 3-width)
        self.assertAlmostEqual(estimates["adaptation_state"]["adjusted"][1], 3+width)

    def test_full_archive_and_tampering(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            base = root/audit.STUDY
            save(base/"panel.json", dict(rows=panel(61)))
            save(base/"decisions.json", dict(histories=histories()))
            save(root/audit.points.STUDY/"decisions.json", dict(histories=donors()))
            expected = reference()
            save(base/"results.json", expected)
            report = audit.verify(root)
            self.assertEqual(report["pairs"], 30)
            self.assertEqual(report["directions"], 60)
            self.assertEqual(report["unpaired_groups"], 1)
            self.assertEqual(report["verified_cells"], 21600)
            self.assertEqual(report["verified_intervals"], 12)
            self.assertLess(report["max_abs_error"], 1e-10)
            for label in ("adaptation", "adjusted"):
                bad = deepcopy(expected)
                if label == "adaptation":
                    bad["tables"][label]["6-empirical"][0][29] = .5
                else:
                    bad["statistics"]["contrasts"]["direct_zero"][label][0] = 0
                save(base/"results.json", bad)
                with self.subTest(label=label), self.assertRaisesRegex(ValueError, label):
                    audit.verify(root)


if __name__ == "__main__":
    unittest.main()
