"""Analytical checks using invented returns. No file access or model requests."""
from copy import deepcopy
from fractions import Fraction as Q
import unittest

import attribution as a
from reader import digest, wire


def arm(changed=None):
    # b=2, c=4. All acceptances earn 3. A withdrawal earns 1 and refusal 0.
    actions = ["A"]*20
    forced = ["1"]*20
    losses = [0]*4
    waves = [Q(3)]*5
    if changed is not None:
        index, choice = changed
        actions[index], forced[index] = choice, "0"
        cost = 2 if choice == "W" else 3
        losses[2 if choice == "W" else 0] = cost
        waves[index//4] -= Q(cost, 4)
    return dict(actions="".join(actions), forced="".join(forced),
                costs=list(map(str, losses)), mean=str(sum(waves[1:])/4),
                waves=list(map(str, waves)))


def fixture():
    offers = [[[["1", "1", "2", "4"] for j in range(4)] for g in range(5)] for e in range(2)]
    stats = dict(episodes=2, alternatives=["a", "b", "c", "d"],
                 batch_sizes=[20]*40, batch_journals=[2]*40)
    design = dict(published=True, offer_digest=digest(wire(offers)), stats=stats)
    panels = []
    for e in (1, 2):
        policies, counters = {"fixed": arm()}, {}
        for p in range(3):
            for v in (1, 3, 5):
                for mode in ("matched", "rotated"):
                    key = f"{p}-carry-r{v}-{mode}"
                    change = None
                    if e == 1 and v != 1:
                        change = (4, "W" if v == 3 else "R")
                    if e == 2 and v == 5 and p == 0 and mode == "rotated":
                        change = (9, "W")
                    policies[key] = arm(change)
                    counters[key] = dict(changed=0, across=0)
        panels.append(dict(policies=policies, attribution=counters))
    carry = {"r3-r1": dict(mean="-1/16", by_episode=["-1/8", "0"], by_sequence=["-1/16"]*3),
             "r5-r3": dict(mean="-1/32", by_episode=["-1/16", "0"], by_sequence=["-1/32"]*3)}
    comparisons = dict(increments=dict(carry=carry), contrasts={"carry-r5-vs-rotated": dict(mean="1/48")})
    return offers, dict(episodes=panels, design=digest(wire(design)), comparisons=comparisons), design


class Attribution(unittest.TestCase):
    def test_pairing_across_all_shared_sequences(self):
        data = fixture()
        original = deepcopy(data)
        out = a.analyze(*data)
        self.assertEqual(data, original)
        first, second = (out["contrasts"][key] for key in ("r3-r1", "r5-r3"))
        self.assertEqual(first["overall"]["keep"]["contribution"], "-1/16")
        self.assertEqual(first["overall"]["entry"]["count"], 0)
        self.assertEqual(first["overall"]["transitions"]["AW"]["worse"], 3)
        self.assertEqual(second["overall"]["entry"]["contribution"], "-1/32")
        self.assertEqual(second["overall"]["transitions"]["WR"]["worse"], 3)
        self.assertEqual(len(first["changed_slots"]), 1)
        self.assertEqual(first["changed_slots"][0]["changes"], [[p, "AW", "10", "-2"] for p in range(3)])
        self.assertEqual(out["overlap"]["r3-r1 vs r5-r3"],
                         dict(episode_wave=1, opportunity=1, opportunity_sequence=3))

    def test_omissions_do_not_count_replicates_as_new_candidates(self):
        contrasts = a.analyze(*fixture())["contrasts"]
        omitted = contrasts["r3-r1"]["deletions"]
        self.assertEqual(omitted["opportunity"]["units"], 32)
        self.assertEqual(omitted["opportunity"]["minimum"], "-2/31")
        self.assertEqual(omitted["opportunity"]["first_max"], [1, 2, 1])
        self.assertEqual(omitted["opportunity"]["maximum"], "0")
        self.assertEqual(omitted["episode_wave"]["minimum"], "-1/14")
        self.assertEqual(omitted["episode"]["minimum"], "-1/8")
        self.assertEqual(omitted["candidate"]["minimum"], "-1/12")
        self.assertEqual(omitted["wave"]["minimum"], "-1/12")
        self.assertEqual(omitted["sequence"]["maximum"], "-1/16")
        treatment = contrasts["r5-matched-minus-rotated"]
        self.assertEqual(treatment["overall"]["mean"], "1/48")
        self.assertEqual(treatment["overall"]["transitions"]["WA"]["better"], 1)
        self.assertEqual(treatment["deletions"]["sequence"]["first_min"], [0])

    def test_donor_signs_and_last_wave(self):
        wave = [(1, 1, 2, 3), (1, 1, -2, 3), (-1, 0, -2, 3), (-1, 0, 2, 3)]
        panels = [dict(attribution={"p-rotated": dict(changed=2, across=2)})]
        result = a._rotation([[wave[:1]*4]*4+[wave]], panels)
        self.assertEqual(result["preceding"]["changed"], 0)
        self.assertEqual(result["all"]["pairs"], 20)
        self.assertEqual(result["all"]["either"], 4)
        self.assertEqual(result["all"]["trial_sign"], 2)
        self.assertEqual(result["all"]["across"], 2)
        self.assertEqual(result["all"]["both"], 0)

    def test_refusal_can_change_forced_decision_without_reward(self):
        row = a.Change(1, 2, 1, 1, "RR", "01", Q(0))
        stats = a._summary([row])
        self.assertEqual(stats["forced_only"], 1)
        self.assertEqual(stats["active_slots"], 0)
        self.assertEqual(stats["mean"], "0")
        self.assertIsNone(a._delete([row], lambda x: x[:3]))

    def test_tampering_and_insufficient_support(self):
        for path, value in [
            ((0, 0, 0, 0, 0), "9"), ((2, "published"), False),
            ((1, "episodes", 0, "policies", "fixed", "mean"), "9"),
            ((1, "episodes", 1, "policies", "2-carry-r3-rotated", "costs", 3), "1"),
            ((1, "episodes", 0, "attribution", "0-carry-r1-rotated", "across"), 1),
            ((1, "comparisons", "increments", "carry", "r3-r1", "mean"), "1"),
        ]:
            data = fixture()
            parent = data
            for k in path[:-1]:
                parent = parent[k]
            parent[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                a.analyze(*data)
        design = dict(published=True, stats=dict(episodes=0), offer_digest=digest(wire([])))
        out = a.analyze([], dict(episodes=[], design=digest(wire(design))), design)
        self.assertEqual(out["episodes"], 0)


if __name__ == "__main__":
    unittest.main()
