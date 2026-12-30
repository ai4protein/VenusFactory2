"""Compare full numerical summaries with hand-computed changes on simulated evidence."""

from unittest import TestCase

from contrasts import DEN, panel
from decisions import World
from experience import ARMS
from findings import arrange, diagnostics, materials, publication_sensitivity
from pricing import Catalogue, detailed
from retrieval import SCORES
from test_readout import ideas, simulated, spec
from test_trial import invented
from trial import INITIAL
from valuation import METHOD, SLOTS


def demo_data():
    world = World(simulated(), spec())
    data = {k: invented() for k in SCORES}
    programs = ideas()
    response = world.trajectory(programs)
    entries = {(b, a): programs for b in range(8) for a in ARMS}
    case = []
    for b, a in entries:
        prev = INITIAL.export()
        for g, new in enumerate(programs, 1):
            current = new["algorithm"] if new else prev
            changed = [k for k in prev if prev[k] != current[k]]
            case.append(
                dict(
                    case=f"{b}-{a}-{g}",
                    arm=a,
                    block=b,
                    generation=g,
                    changed=changed,
                    proposal=new,
                    status="valid" if new else "failed_delivery",
                )
            )
            prev = current
    return world, data, case, entries, response


class Ledgers(TestCase):
    def test_ties_and_roles(self):
        ledger = Catalogue(METHOD)
        ledger.trial(0, 6, 0, [0, 10000, 25000])
        ledger.trial(1, 6, 1, [50000, 30000, 50000])
        ledger.trial(1, 7, 2, [30000, None, 0])
        info = ledger.export()
        self.assertEqual(info["journals"]["offered"], 2)
        self.assertEqual(info["blocks"]["offered"], 2)
        self.assertEqual(info["events"]["tie_best"], 1)
        self.assertEqual(info["events"]["declined_both"], 1)
        self.assertEqual(info["events"]["costly_harm_install"], 1)
        self.assertEqual(info["events"]["costly_harm_restore"], 1)
        self.assertEqual(info["sums"]["regret_keep"], 25000)
        self.assertEqual(
            detailed([0, 1, 2] * 8, [(0, 10000, 25000), (50000, 30000, 50000), (30000, 0, 0)] * 8),
            tuple(-8 * SLOTS * t for t in (25000, 20000, 30000)),
        )

    def test_summary(self):
        world, data, logs, entries, response = demo_data()
        scores, accounts, ref = materials(data, spec(), world.base(), entries, lambda b, a: response)
        paired = arrange(scores, world.order)
        diag = diagnostics(scores, logs, world.order)
        self.assertEqual(len(paired), 8)
        self.assertEqual(diag["block_denominator"], DEN * 3)
        self.assertEqual(len(ref["methods"]), 3)
        ledger = accounts["matched"]
        self.assertEqual(ledger["native"][3]["events"]["failed"], 24)
        self.assertEqual(ledger["native"][3]["events"].get("offered", 0), 0)
        for i, metric in enumerate(("adapted", "approval")):
            results = diag["arms"]["matched"]["all"][metric]
            expected = [
                v["sums"]["utility"] * (1 if i else SLOTS) for v in ledger[("methods", "approvals")[i]]
            ]
            self.assertEqual(results, expected)
            self.assertEqual(results[-1], results[-2])
        for i, j in enumerate(world.order):
            row = paired[0][i]
            contrasts = panel(row)
            self.assertEqual(contrasts["learn/adapted_change_absent"], 0)
            score = row["matched"]
            self.assertIn("other", score)
            self.assertIn("foreign_path", score)
            self.assertEqual(score["native"][0], score["adapted"][0])
            self.assertEqual(score["adapted"], score["first"])
            self.assertEqual(score["fixed"], [score["adapted"][0]] * 5)
            stack = response["paths"]["active"][i]
            self.assertEqual(score["native"][4], score["adapted"][stack[3][3]])
            self.assertEqual(score["adapted"][0], ref["selectors"][i]["root"])
            self.assertEqual(ref["methods"][i][0], sum(data["mrr"][j][3][0]) * 24 * 24)
            self.assertEqual(
                score["learning"],
                [x - y for x, y in zip(score["adapted"], score["cold"], strict=True)],
            )
        report = publication_sensitivity(
            paired,
            world.order,
            {8: dict(publishers=[1, None]), 9: dict(publishers=[1, 2]), 10: dict(publishers=[2, 2])},
        )
        self.assertEqual(report["unknown"], [8])
        self.assertEqual(report["counts"], {"1": 2, "2": 2})
        bounds = report["effects"]["learn/benefit"]
        self.assertEqual(bounds["largest"][3], DEN * 8)
        self.assertEqual(bounds["smallest"][1], 2)
        self.assertEqual(len(diag["arms"]["matched"]["hypotheses"]), 32)
        self.assertNotIn("revised", diag["arms"]["matched"]["hypotheses"][3])
        self.assertEqual(diag["arms"]["matched"]["hypotheses"][0]["reset"], 0)
