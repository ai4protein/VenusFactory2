"""Synthetic row-level and public-only checks of the supply diagnostic."""
from copy import deepcopy
from datetime import date, timedelta
from fractions import Fraction as Q
from hashlib import sha256
import unittest

import audit_supply as audit
import lag_panel
import supply


def example():
    # Exactly 48 initialization observations make a larger allocation impossible.
    venues = [[] for _ in range(4)]
    for i in range(1000):
        journal = f"synthetic-{i}"
        panel = int(sha256(("lag-panel-v1/"+journal).encode()).hexdigest(), 16) % 4
        venues[panel].append(journal)
        if all(len(group) >= 3 for group in venues):
            break
    rows = []

    def add(day, key, lag):
        when = date(2022, 1, 1)+timedelta(days=day-1)
        rows.append(dict(number=str(len(rows)+101), date=when.isoformat(), venue=key,
                         indexed=(when+timedelta(days=lag)).isoformat()))

    for p, group in enumerate(venues):
        a, b, c = group[:3]
        for i in range(12):
            add(1+i, a if i < 7 else b, 14 if i < 7 else 0)
        add(45, b, 100)
        for j in range(20):
            day = 46+16*j
            add(day, a, [1, 7, 8, 90, 91][(j+p) % 5])
            add(day+7, b, [-2, 0, 2, 100][(3*j+p) % 4])
            if j >= 6:
                add(day+3, c, (j*p+9) % 16)
            if j % 4 == p:
                add(day+1, b, -1)
    panels, info = lag_panel.allocate(rows, {"synthetic": True})
    bank = lag_panel.build(rows, panels, info)
    return rows, panels, bank, supply.run(rows, panels, bank)


class SupplyAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.panels, cls.bank, cls.report = example()

    def test_both_interfaces(self):
        public = audit.verify_public(self.bank, self.report)
        self.assertEqual(public, dict(panels=4, windows=80, nominations=32,
                                     scored_records=104, row_replay=False))
        full = audit.verify(self.rows[::-1], self.panels, self.bank, self.report)
        self.assertEqual(full, dict(public, row_replay=True))
        self.assertEqual(set(self.report["explanation"]["previous"]), {"none", "one", "2-4", "5+"})
        self.assertEqual(set(self.report["explanation"]["lag"]), set(audit.DATES))

    def test_exact_shrinkage_and_infinite_strength(self):
        history = [[("a", 0, 1), ("b", 1, 0), ("c", 1, 0)]]
        self.assertEqual(audit._extension(history, [("a", 0), ("u", 0)]),
                         [((750000, 375000, 375000, 444444), 1),
                          ((375000, 375000, 375000, 444444), 0)])
        history = [[("a", 0, 1)]*2+[("b", 1, 0)]*2]
        self.assertEqual(audit._extension(history, [("a", 0)]),
                         [((833333, 1000000, 1000000, 1000000), 2)])
        # Ten concordant and four discordant ordered pairs yield rho=3/7.
        history = [[("a", 0, 1)]*3+[("b", 1, 0)]*2+[("b", 1, 1)]+[("c", 1, 0)]*2]
        wanted = tuple(round(x*10**6) for x in (Q(7, 8), Q(10, 11), Q(13, 17), Q(127, 143)))
        self.assertEqual(audit._extension(history, [("a", 0)]), [(wanted, 3)])

    def test_nomination_ties_and_oracle(self):
        window = [[Q(0)]*9 for _ in range(4)]
        window[2][1], window[3][1] = Q(10), Q(-40)
        self.assertEqual(audit._trial(window, 0, 5), dict(action="R", candidate=None,
                                                         gain="0", oracle="5"))
        window[0][0] = window[1][1] = Q(1)
        window[2][0] = Q(-1)
        self.assertEqual(audit._trial(window, 0, 5), dict(action="W", candidate="q",
                                                         gain="-1/2", oracle="5"))
        window[0][5], window[2][5], window[3][5] = Q(2), Q(2), Q(11)
        self.assertEqual(audit._trial(window, 0, 9), dict(action="A", candidate="jeffreys",
                                                         gain="13/2", oracle="13/2"))

    def test_each_new_forecast_requires_rows(self):
        # Perturb one warm-up loss by one squared millionth. Public identities
        # cannot by themselves distinguish the fabricated model from a real one.
        stats = self.bank["panels"][0]["windows"][0]
        denominator = stats["n"]*10**8
        for i in range(5, 9):
            report = deepcopy(self.report)
            current = Q(report["offers"][0][0][i])
            delta = 1 if stats["errors"][6]-current*denominator > 0 else -1
            report["offers"][0][0][i] = str(current+Q(delta, denominator))
            audit.verify_public(self.bank, report)
            with self.subTest(index=i), self.assertRaisesRegex(ValueError, "forecasts"):
                audit.verify(self.rows, self.panels, self.bank, report)

    def test_influence_and_stratum_membership_require_rows(self):
        report = deepcopy(self.report)
        report["explanation"]["journals"] += 1
        audit.verify_public(self.bank, report)
        with self.assertRaisesRegex(ValueError, "journal influence"):
            audit.verify(self.rows, self.panels, self.bank, report)
        report = deepcopy(self.report)
        data = report["explanation"]["previous"]
        for label, delta in (("one", 1), ("5+", -1)):
            data[label]["gain"] = str(Q(data[label]["gain"])+delta)
        audit.verify_public(self.bank, report)
        with self.assertRaisesRegex(ValueError, "previous attribution"):
            audit.verify(self.rows, self.panels, self.bank, report)

    def test_public_rejects_changed_statistics_and_tally(self):
        for key in ("old", "enriched"):
            for field in ("feasible", "gain", "oracle", "panels", "waves", "overall", "cells"):
                bad = deepcopy(self.report)
                result = bad["comparisons"][key]
                result[field] = not result[field] if field == "feasible" else None
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    audit.verify_public(self.bank, bad)
        for label in ("largest", "total", "without_largest"):
            bad = deepcopy(self.report)
            data = bad["explanation"]
            data[label] = str(Q(data[label])+1)
            with self.subTest(label=label), self.assertRaises(ValueError):
                audit.verify_public(self.bank, bad)
        for i in range(5):
            bad = deepcopy(self.report)
            bad["offers"][0][1][i] = str(Q(bad["offers"][0][1][i])+1)
            with self.subTest(option=i), self.assertRaises(ValueError):
                audit.verify_public(self.bank, bad)

    def test_public_rejects_source_and_unquantized_gains(self):
        bad = deepcopy(self.report)
        bad["offers"][0][0][8] = "1/1000000000000000000000"
        with self.assertRaisesRegex(ValueError, "implied error"):
            audit.verify_public(self.bank, bad)
        with self.assertRaisesRegex(ValueError, "source"):
            audit.verify_public(self.bank, dict(self.report, source="0"*64))
        with self.assertRaises(ValueError):
            audit.verify_public(self.bank, dict(self.report, private=[]))
        bad = deepcopy(self.report)
        bad["unconditional"]["half"] = "0/1"
        with self.assertRaisesRegex(ValueError, "unconditional"):
            audit.verify_public(self.bank, bad)

    def test_rehashed_public_history_is_still_checked(self):
        for field in ("recent", "selector", "initial"):
            bank = deepcopy(self.bank)
            panel = bank["panels"][0]
            if field == "recent":
                panel["windows"][0]["distances"][2] += 1
            if field == "selector":
                panel["windows"][0]["errors"][5] += 1
            if field == "initial":
                panel["observed"][0][1] += 1
            report = dict(self.report, source=sha256(audit._wire(bank)).hexdigest())
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.verify_public(bank, report)


if __name__ == "__main__":
    unittest.main()
