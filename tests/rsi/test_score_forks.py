"""Small fabricated ratings and paired paths for the conditional analysis."""
from copy import deepcopy
import json
import unittest

from scripts.evidence_lab import score_forks as audit

dm = audit.dm
ANCHOR = [1, 0, 0, 0, 0]
REVERSE = [0, 1, 0, 0, 0]
DESIGN = dict(anchor=ANCHOR, menu=[w for w in dm.BANK if w != ANCHOR])
START = dict(rule=dm.START, weights=ANCHOR)
ALWAYS = dict(gate=-10001, carry=50, cuts=[-10001]*9)
WEAK = dict(rule=ALWAYS, weights=REVERSE)


def panel(n=150):
    return [dict(topic=str(i), family=str(i), items=[
        [j, 21-j, 21-j, 21-j, 21-j, int(j <= 10)*5000, 0] for j in range(1, 21)
    ]) for i in range(n)]


def row(slot, proposed, action="accept"):
    if proposed is None:
        return dict(slot=slot, before=START, after=START, proposal=None, error="invalid_program")
    pair = {"accept": (1, 1), "rollback": (-1, -1)}[action]
    event = dm.triage(dm.START, [*pair, 5])
    return dict(slot=slot, before=START, proposal=proposed, error=None, rank=event,
                anchor_check=dm.triage(dm.START, [0, 0, 0]), upgrade=event,
                after=proposed if action == "accept" else START)


def forks():
    return [dict(chain=c, generation=g, identical=g == 2, record=row(f"r{c}-{g}", START),
                 replay=row(f"p{c}-{g}", WEAK, "rollback" if g == 2 else "accept"))
            for c in range(1, 7) for g in range(2, 6)]


class Conditional(unittest.TestCase):
    def test_proposed_vs_actual(self):
        result = audit.score_forks(panel(), DESIGN, forks()[::-1])
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        overall, same, diff = [result["groups"][name] for name in ("all", "identical", "different")]
        self.assertEqual((overall["pairs"], same["pairs"], diff["pairs"]), (24, 6, 18))
        self.assertEqual(result["panel"]["triples"], 50)
        self.assertEqual(result["panel"]["slots"], 48)
        self.assertEqual(overall["both_valid"], 24)
        self.assertEqual(overall["upgrade_disagreements"], 6)
        self.assertEqual(overall["rank_disagreements"], 6)
        self.assertEqual(overall["anchor_check_disagreements"], 0)
        self.assertEqual(overall["proposed"]["quality"]["pp"], 50)
        self.assertEqual(overall["retained"]["quality"]["pp"], 37.5)
        self.assertEqual(overall["retained"]["quality"]["paired"], dict(wins=18, losses=0, ties=6))
        self.assertEqual(overall["retained"]["quality"]["leave_chain"], [37.5]*2)
        self.assertEqual(overall["retained"]["quality"]["leave_triple"], [37.5]*2)
        self.assertEqual(overall["retained"]["credit_triples_changed"], 18*50)
        self.assertEqual(same["retained"]["equal_parameters"], 6)
        self.assertEqual(same["retained"]["action_changes"], 0)
        self.assertGreater(same["proposed"]["risk"]["pp"], 0)
        self.assertEqual(same["retained"]["risk"]["pp"], 0)
        self.assertEqual(diff["retained"]["risk"]["pp"], diff["proposed"]["risk"]["pp"])
        self.assertEqual(diff["retained"]["choice_changes"], diff["retained"]["comparisons"])
        self.assertEqual(result["pairs"][0]["proposed"]["delta"]["weights"], [1, -1, 0, 0, 0])

    def test_failures_and_empty_stratum(self):
        records = forks()
        for f in records:
            f["identical"] = False
        records[0]["record"] = row("failed", None)
        result = audit.score_forks(panel(151), DESIGN, records)
        absent = result["groups"]["identical"]
        self.assertIsNone(absent["retained"]["quality"]["pp"])
        self.assertEqual(absent["pairs"], 0)
        self.assertEqual(len(result["panel"]["omitted"]), 1)
        self.assertEqual(result["groups"]["all"]["failures"], dict(record=1, replay=0))
        self.assertEqual(result["groups"]["all"]["both_valid"], 23)
        self.assertEqual(result["pairs"][0]["proposed"]["quality"]["record"], 50)
        self.assertEqual(result["pairs"][0]["retained"]["quality"]["pp"], 0)
        self.assertEqual(result["pairs"][0]["upgrade_disagreements"], 0)

    def test_proportional_weights_and_leave_chain(self):
        records = forks()
        for f in records:
            f["identical"] = f["chain"] == 1
            if f["chain"] == 1:
                f["replay"] = row(f"alt{f['generation']}", dict(START, weights=[9, 0, 0, 0, 0]))
        result = audit.score_forks(panel(), DESIGN, records)["groups"]
        first = result["identical"]["proposed"]
        self.assertEqual(first["proportional_weights"], 4)
        self.assertEqual(first["equal_weights"], 0)
        self.assertEqual(first["equal_rules"], 4)
        self.assertIsNone(first["quality"]["leave_chain"])
        overall = result["all"]["proposed"]["quality"]
        self.assertEqual(overall["leave_chain"], [40, 50])
        self.assertEqual(overall["by_chain"]["1"], 0.)
        self.assertEqual(overall["by_chain"]["6"], 50.)

    def test_invalid_inputs(self):
        for key, change in (("chain", True), ("generation", 1), ("identical", 1)):
            records = forks()
            records[-1][key] = change
            with self.assertRaises(ValueError):
                audit.score_forks(panel(), DESIGN, records)
        with self.assertRaises(ValueError):
            audit.score_forks(panel(), DESIGN, forks()[:-1])
        with self.assertRaises(ValueError):
            audit.score_forks(panel(147), DESIGN, forks())
        for key, value in (("before", WEAK), ("after", WEAK), ("slot", "p1-2"),
                           ("proposal", None), ("error", "timeout")):
            records = deepcopy(forks())
            records[0]["record"][key] = value
            with self.assertRaises(ValueError):
                audit.score_forks(panel(), DESIGN, records)

    def test_paired_triple_deletion(self):
        # Three triples. Omitting the first yields -1.5, second +0.5, last +2.
        out = audit._measure([([6, 2, -4], [2, 2, -2]), ([4, 0, -6], [0, 0, -2])],
                             [1, 2], 1, 1)
        self.assertEqual(out["leave_triple"], [-1.5, 2.])
        self.assertEqual(out["leave_chain"], [0., 2/3])
        self.assertEqual(out["paired"], dict(wins=1, losses=0, ties=1))
