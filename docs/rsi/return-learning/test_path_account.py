"""Synthetic checks of prefix strata, path attribution and writer sensitivity."""
from copy import deepcopy
from unittest import TestCase

import path_account as account


def policy(offer, gate):
    return account.Program({"offer": offer, "restore": gate})


def cost(tick, hits):
    return sum((tick-120*int(j < hits))**2 for j in range(3))


SUPPORT = ((0, 0, 1, 3),)*6
HOLD = policy("c", 0)
RESTORE = policy("c", 1)


class PathAccounting(TestCase):
    def test_nine_paper_strata_ignore_support_and_final_hits(self):
        targets = ((0, 0, 0, 3), (3, 3, 3, 0), (0, 0, 1, 0),
                   (3, 3, 2, 3), (0, 3, 3, 3), (1, 0, 0, 1))
        groups = [(SUPPORT, targets)]
        self.assertEqual(account.incidence(groups),
                         dict(journals=6, hits=10, three_hits=3, zero_hits=2,
                              all_positive_prefix=1, all_negative_prefix=1))
        record = account.offer_and_gate(HOLD, RESTORE, groups)
        self.assertEqual(record["frequency"], {"none": 1, "mixed": 4, "all": 1})
        # With offer c, the old prediction is c and the new prediction is r.
        deltas = [cost(15*(x+y+1), z) - cost(24*(x+1), z) for x, y, _, z in targets]
        self.assertEqual(record["by_prefix"], {"none": deltas[0], "all": deltas[1],
                                               "mixed": sum(deltas[2:])})
        self.assertEqual(record["changes"], dict(offer=0, forecast=6, return_action=6,
                         improved=sum(v > 0 for v in deltas), worsened=sum(v < 0 for v in deltas)))
        report = account.partition([(HOLD, RESTORE)]*3, groups)
        # Each stratum contributes to the overall mean using all six targets.
        for label, total in record["by_prefix"].items():
            self.assertAlmostEqual(report["by_prefix"][label], total*1000/(43200*6), places=8)
        self.assertAlmostEqual(sum(report["by_prefix"].values()), report["overall"], places=8)

    def test_two_orders_and_component_interaction(self):
        groups = [(SUPPORT, ((0, 3, 3, 3),)*6)]
        start, end = policy(0, 0), policy(1, 1)
        # Four forecasts in order: c=.5, r=.2, q=1, r=.2.
        report = account.partition([(start, end)]*3, groups)
        self.assertEqual(report["losses"], [250, 640, 0, 640])
        self.assertEqual(report["offer"], (250 + 0)/2)
        self.assertEqual(report["gate"], (-390 - 640)/2)
        self.assertEqual(report["overall"], -390)
        self.assertEqual(report["offer"] + report["gate"], report["overall"])
        self.assertEqual(report["by_prefix"], {"none": 0, "mixed": -390, "all": 0})
        reverse = account.partition([(end, start)]*3, groups)
        for k in ("offer", "gate", "overall"):
            self.assertEqual(reverse[k], -report[k])
        mixed = account.partition([(start, end), (end, start), (start, start)], groups)
        self.assertEqual([mixed[k] for k in ("offer", "gate", "overall")], [0, 0, 0])

    def test_hybrids_recompute_both_support_actions_and_offer(self):
        targets = ((0, 0, 1, 3),)*6
        other = ((0, 0, 1, 0),)*6
        r, b = cost(24, 3)*6, cost(15, 3)*6
        # With q=r, b=r and no miss is possible. With q=1, b=c=.125.
        # The miss gate declines the first support row and learns to return
        # only after that row has positive final gain. Always returning would
        # leave the miss statistic at zero throughout the same support.
        for start in (policy("r", 1), policy(1, 1)):
            end = policy(1, "miss")
            good = account.offer_and_gate(start, end, [(SUPPORT, targets)])
            bad = account.offer_and_gate(start, end, [(other, targets)])
            self.assertEqual(good["costs"], [r, r, r, r])
            self.assertEqual(bad["costs"], [r, r if start.offer == "r" else b, r, b])
            self.assertEqual(good["changes"]["forecast"], 0)
            self.assertEqual(good["changes"]["offer"], 6 if start.offer == "r" else 0)
            self.assertEqual(bad["changes"]["forecast"], 6)
            # No update from a preceding target or a different support group.
            for order in ((SUPPORT, other), (other, SUPPORT)):
                both = account.offer_and_gate(start, end, [(h, targets) for h in order])
                self.assertEqual(both["costs"], [a+c for a, c in zip(good["costs"], bad["costs"])])
                self.assertEqual(both["changes"]["return_action"], 6)

    def test_writer_omission_preserves_pairing_and_mode(self):
        groups = [(SUPPORT, ((0, 3, 3, z),)*6) for z in (0, 1)]
        programs = {}
        for arm, versions in (("paired", (RESTORE, HOLD, HOLD)),
                              ("permuted", (HOLD, RESTORE, HOLD)),
                              ("unaided", (HOLD, HOLD, RESTORE))):
            programs.update({(arm, i, 4): p for i, p in enumerate(versions)})
        # Mean final hit rate is 1/6. b=.8 in recent and .5 in own.
        for mode, advantage in (("recent", 400), ("own", 110)):
            report = account.paired_evidence(programs, groups, mode)
            d = advantage
            self.assertEqual(report["permuted"],
                             dict(by_writer=[d, -d, 0], omit=[-d/2, d/2, 0]))
            self.assertEqual(report["unaided"],
                             dict(by_writer=[d, 0, -d], omit=[-d/2, 0, d/2]))

    def test_endpoint_checks_use_g0_g4_and_g2_g3(self):
        updates = [dict(active=p.to_data()) for p in (HOLD, RESTORE, HOLD, RESTORE)]
        programs = [dict(arm=arm, line=i, start=HOLD.to_data(), updates=updates)
                    for i in range(3) for arm in ("paired", "permuted", "unaided")]
        held = {"synthetic": [[[0, 3, 3, 0] for _ in range(12)]]}
        profiles = {"paired": [dict(warm=v) for v in (250, 250, 40, 250, 40)]}
        answers = {"synthetic": {"results": {"own": {"profiles": profiles}}}}
        raw = deepcopy((programs, held, answers))
        result = account.changes(programs, held, answers)["endpoints"]["synthetic"]
        self.assertEqual(raw, (programs, held, answers))
        self.assertEqual(result["final"]["overall"], 210)
        self.assertEqual(result["third"]["overall"], -210)
        profiles["paired"][2]["warm"] = 41
        with self.assertRaises(ValueError):
            account.changes(programs, held, answers)
