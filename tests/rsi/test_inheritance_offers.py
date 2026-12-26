"""Synthetic accepted, declined, withdrawn and failed generator offers."""
from copy import deepcopy
import json
import unittest

from scripts.evidence_lab import inheritance_offers as analysis


START = dict(gate=0, carry=50, cuts=[0]*9)
LOWER = dict(START, gate=-2000)
GATE = dict(seed=START, axis=[1000, 0]+[0]*9, window=2)
CARRY = dict(seed=START, axis=[0, 10]+[0]*9, window=3)


def group(i, values=(-1000, 2000, 2000)):
    return dict(topic=i, reviews=[[[5000]+[5000+x]*15 for x in values*3] for _ in range(6)])


def inputs():
    paths = {}
    for c in range(1, 7):
        paths[f"{c}-empirical"] = [dict(retained=None, after=START) for _ in range(5)]
        for arm in ("active", "frozen", "state"):
            path = []
            for g, action in enumerate(("reject", "accept", "failed", "rollback", "reject"), 1):
                slot = f"g{g}-c{c}-"+("shared" if g == 1 else arm)
                generator = GATE if g < 3 else CARRY
                # On the failed call the historical incumbent refitted to START.
                # Its inherited GATE generator can select LOWER on new groups.
                event = dict(slot=slot, before=START, after=LOWER if g == 2 else START,
                             generator=generator, proposal=LOWER if g == 2 else START,
                             inherited=GATE if g > 2 else None, retained=GATE if g >= 2 else None,
                             error=None)
                if action == "failed":
                    event.update(error="timeout", generator=None, proposal=None)
                else:
                    event["action"] = action
                path.append(event)
            paths[f"{c}-{arm}"] = path
    return paths, [group(i) for i in range(1, 61)]


class OfferDiagnostics(unittest.TestCase):
    def test_all_actions_and_fallback_keep_common_denominators(self):
        h, rows = inputs()
        original = deepcopy((h, rows))
        result = analysis.analyse(h, rows)
        self.assertEqual(original, (h, rows))
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(result["panel"], dict(pairs=30, omitted=0, physical=78, linked=90))
        for arm in ("active", "frozen", "state"):
            self.assertEqual([entry["slots"] for entry in result["arms"][arm]], [6]*5)
            self.assertEqual({k: v["slots"] for k, v in result["by_action"][arm].items()},
                             dict(reject=12, accept=6, failed=6, rollback=6))
            self.assertEqual(result["arms"][arm][2]["failures"], 6)
            self.assertEqual(result["offers"][f"1-{arm}"][0], result["offers"]["1-active"][0])
        first, accepted, failure, withdrawn, last = result["offers"]["6-active"]
        self.assertEqual(first["action"], "reject")
        self.assertEqual(first["by_pair"]["historical_proposal"], [10]*30)
        self.assertEqual(first["by_pair"]["seed"], [10]*30)
        self.assertEqual(first["by_pair"]["proposal"], [10/3]*30)
        self.assertEqual(first["loss_pp"]["retained"], 10)
        self.assertAlmostEqual(first["gain_pp"]["proposal"], 20/3)
        self.assertAlmostEqual(first["gain_pp"]["selection"], -20/3)
        self.assertEqual(accepted["action"], "accept")
        self.assertEqual(accepted["by_pair"]["retained"], [10/3]*30)
        self.assertAlmostEqual(accepted["gain_pp"]["retained"], 20/3)
        self.assertEqual(accepted["gain_pp"]["selection"], 0)
        self.assertEqual(failure["action"], "failed")
        self.assertEqual(failure["error"], "timeout")
        self.assertTrue(failure["used_parent"])
        for name in ("seed", "proposal", "parent", "retained"):
            self.assertEqual(failure["by_pair"][name], [10/3]*30)
        self.assertEqual(failure["by_pair"]["historical_proposal"], [10]*30)
        self.assertFalse(any(failure["gain_pp"].values()))
        self.assertEqual(withdrawn["action"], "rollback")
        self.assertAlmostEqual(withdrawn["gain_pp"]["selection"], 20/3)
        self.assertAlmostEqual(last["gain_pp"]["proposal"], -20/3)
        self.assertFalse(last["used_parent"])

    def test_two_directions_and_odd_last_group(self):
        h, rows = inputs()
        rows[1] = group(2, (-1000, -1000, -1000))
        rows.append(group(61))
        result = analysis.analyse(h, rows)
        self.assertEqual(result["panel"]["omitted"], 1)
        values = result["offers"]["1-active"][0]["by_pair"]
        # Two directions lose 5 and 10 pp. Fitting on test would improve
        # the seed on this pair instead of producing the observed harm.
        self.assertEqual(values["proposal"][0], 7.5)
        self.assertEqual(values["seed"][0], 5)
        rows[0]["reviews"], rows[1]["reviews"] = rows[1]["reviews"], rows[0]["reviews"]
        self.assertEqual(analysis.analyse(h, rows), result)

    def test_inconsistent_linkage_or_decisions_fail(self):
        h, rows = inputs()
        with self.assertRaisesRegex(ValueError, "30 complete"):
            analysis.analyse(h, rows[:-1])
        for g, updates in ((1, dict(generator=CARRY)), (2, dict(slot="g2-c5-state")),
                           (3, dict(proposal=START)), (4, dict(inherited=None)),
                           (5, dict(retained=CARRY)), (5, dict(action="unknown"))):
            malformed = deepcopy(h)
            malformed["5-active"][g-1].update(updates)
            with self.subTest(g=g, updates=updates), self.assertRaises(ValueError):
                analysis.analyse(malformed, rows)
