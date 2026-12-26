"""Synthetic lineage ledgers. No model calls or access to a study ledger."""
from copy import deepcopy
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from scripts.evidence_lab import check_lineage_history as audit


SEED = "50"*32
BASE = dict(generate=[1]+[0]*7, mass=[100, 0, 0, 0], trial=[0]*8,
            review=[0]*9, gate=[0, 50, 0])
SHADOW = dict(BASE, gate=[5, 35, 10])
ARMS = ("adaptive", "blind", "mixed", "fixed")


def allocation():
    def order(v):
        return sha256(v.encode()).hexdigest()

    data, split = {}, {}
    size = {"2022": 87, "2023": 90, "2024": 89, "2025": 89}
    for year, n in size.items():
        data[year] = dict.fromkeys(range(1, n+1), [[[100]*16]*9]*6)
        ids = sorted(data[year], key=lambda t: order(f"vf-operator-split-v1|{year}|{t}"))
        split[year] = dict(prior=ids[:17], adaptation=ids[17:27], training=ids[27:87], unused=ids[87:])
    batches = {}
    for p in range(1, 13):
        by_year = {y: sorted(split[y]["training"], key=lambda i: order(f"vf-operator-train-v1|{y}|{p}|{i}"))
                   for y in size}
        batches[str(p)] = [{y: by_year[y][j:j+4] for y in size} for j in range(0, 60, 4)]
    return data, dict(splits=split, batches=batches, denominator=3672, totals=[367200]*16,
                      prior=[[0]*16]*16, sources=audit.operator_episodes.SOURCES,
                      salts=dict(split="vf-operator-split-v1", train="vf-operator-train-v1",
                                 pairs="vf-operator-pairs-v1"))


def tied_batch(g):
    ranking = {k: dict(n=288 if k == "R" else 0, mistakes=0, z=0, loss=0) for k in "RAW"}
    gate = {k: [16*(g-1) if k == "R" else 0, 0, 0, 0] for k in "RAW"}
    return dict(before=[360000]*16, after=[360000]*16, saving=[0]*16,
                details=dict(shifts=0, by_action=ranking), supervision=dict(saving=[0]*16, by_action=gate))


def ledger():
    # All columns have the same credit. No offer can win either post-G1 vote.
    # Adaptive and fixed always share a prompt despite different acting gates.
    histories = {f"{p}-{arm}": [] for p in range(1, 13) for arm in ARMS}
    assignments, usage = [], {}
    for g in range(1, 6):
        schedule = sorted(histories, key=lambda key: sha256(
            f"vf-lineage-v1|{SEED}|{g}|{key.replace('-', '|')}".encode()).digest())
        slots = {}
        for k in schedule:
            p, arm = k.split("-")
            group = "common" if g == 1 or arm in ("adaptive", "fixed") else arm
            slot = slots.setdefault((p, group), f"g{g}-p{int(p):02}-{arm}")
            error = "timeout" if p == "1" and group == "common" and g in (1, 2) else None
            before = BASE if p == "1" or g == 1 else SHADOW
            status = "failed" if error else "initialize" if g == 1 else "R"
            retained = SHADOW if status == "initialize" else before
            histories[k].append(dict(slot=slot, before=before, retained=retained,
                                     proposal=None if error else SHADOW, error=error,
                                     gate=(BASE if arm == "fixed" else before)["gate"],
                                     action=status, gate_action=status,
                                     scores=[tied_batch(g) for _ in range(3)]))
            usage[slot] = dict(error=error, total_tokens=300,
                               input_tokens=250, output_tokens=50, cached_input_tokens=200)
        assignments.append(list(slots.values()))
    return dict(histories=histories, assignments=assignments, usage=usage)


class HistoryCheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.plan = allocation()
        cls.book = ledger()

    def verify(self, book, seed=SEED, plan=None):
        with patch.object(audit.operator_episodes, "_history", return_value=self.data):
            return audit.verify(plan or self.plan, [100]*16, book, seed=seed)

    def test_full_ledger_shared_calls_and_shadow(self):
        result = self.verify(self.book)
        self.assertEqual((result["logical"], result["physical"]), (240, 156))
        self.assertEqual((result["logical_failures"], result["physical_failures"]), (6, 2))
        self.assertEqual(result["ranking_opportunities"], dict(R=207360, W=0, A=0))
        self.assertEqual(result["supervisor_windows"], dict(R=23040, W=0, A=0))
        self.assertEqual(result["credit_pairs"], 11520)
        self.assertEqual(result["gate_actions"], dict(R=190, initialize=44, failed=6))
        self.assertTrue(result["allocation_seed_checked"])
        self.assertFalse(self.verify(self.book, seed=None)["allocation_seed_checked"])
        json.dumps(result, allow_nan=False)

    def test_window_rotations_and_opposing_gates(self):
        # All two-group slices have mean 0.5 and MAD 1.5.
        bank = [[-1, 2]*8, [0]*16]
        base = [0, 50, 0]
        reject = audit._supervision(base, [100, 50, 0], bank)
        self.assertEqual(reject["saving"], [-2]*16)
        self.assertEqual(reject["by_action"]["R"], [32, 16, 32, 16])
        withdraw = audit._supervision(base, [0, 50, 100], bank)
        self.assertEqual(withdraw["saving"], [-1]*16)
        self.assertEqual(withdraw["by_action"]["W"], [16, 16, 16, 16])
        # With a single positive value, both origins 15 and 0 can reach it in A.
        spike = audit._supervision([100, 50, 0], base, [[1]+[0]*15])
        self.assertEqual(spike["by_action"]["A"], [2, 0, 0, 2])
        self.assertEqual(spike["by_action"]["R"], [14, 2, 4, 0])

    def test_nonzero_regret_and_signed_z(self):
        group = [[[0, 100]+[0]*14, [0, 40]+[0]*14, [0, 50]+[0]*14]*3 for _ in range(6)]
        rule = dict(BASE, generate=[0]*4+[1, 0, 0, 0])
        stats = audit._group(rule, [0]*16, group)
        self.assertEqual(stats["R", "n"], 18)
        self.assertEqual(stats["R", "mistakes"], 18)
        self.assertEqual(stats["R", "z"], 18*5000)
        self.assertEqual(stats["R", "loss"], 18*9000)
        self.assertEqual(stats["shifts"], 18)
        self.assertEqual(stats["credit"], 0)

    def test_separate_inheritance_before_c(self):
        events = deepcopy(self.book["histories"]["2-adaptive"])
        candidate = dict(BASE, generate=[0]*8, gate=[-20, 10, 0])
        # A and B favor installing only the gate. C has the opposite sign.
        events[1].update(proposal=candidate, action="R", gate_action="A")
        after = dict(SHADOW, gate=candidate["gate"])
        events[1]["retained"] = after
        for e in events[2:]:
            e.update(before=after, gate=after["gate"], retained=after)
        for phase, value in zip(events[1]["scores"], (10, 10, -100), strict=True):
            phase["saving"] = [-value]*16
            phase["supervision"]["saving"] = [value]*16
        ids = self.plan["batches"]["2"]
        responses = [row for event in events for row in event["scores"]]
        with patch.object(audit, "_batch", side_effect=responses) as mock:
            audit._path(2, "adaptive", events, ids, None)
        self.assertEqual(mock.call_count, 15)
        events[1]["gate_action"] = "R"
        with patch.object(audit, "_batch", side_effect=responses) as mock:
            with self.assertRaisesRegex(ValueError, "independent votes"):
                audit._path(2, "adaptive", events, ids, None)
        # The incorrect vote is detected before the terminal batch is consumed.
        self.assertEqual(mock.call_count, 5)

    def test_corrupt_ledgers(self):
        for edit in (lambda e: e["scores"][0]["before"].__setitem__(0, 0),
                     lambda e: e["scores"][1]["details"]["by_action"]["R"].update(mistakes=1),
                     lambda e: e["scores"][2]["supervision"]["saving"].__setitem__(15, 1),
                     lambda e: e["scores"][2]["after"].__setitem__(0, 360000.0),
                     lambda e: e.update(gate_action="A"),
                     lambda e: e.update(retained=BASE)):
            b = deepcopy(self.book)
            edit(b["histories"]["2-adaptive"][1])
            with self.assertRaises(ValueError):
                self.verify(b)
        plan = deepcopy(self.plan)
        plan["batches"]["1"][0]["2022"].reverse()
        with self.assertRaisesRegex(ValueError, "allocation"):
            self.verify(self.book, plan=plan)

    def test_corrupt_sharing_status_and_usage(self):
        for edit in (lambda b: b["assignments"][0].reverse(),
                     lambda b: next(iter(b["usage"].values())).update(cached_input_tokens=251),
                     lambda b: b["histories"]["1-fixed"][0].update(error="different"),
                     lambda b: b["histories"]["1-adaptive"][2].update(
                         slot=b["histories"]["1-blind"][2]["slot"])):
            changed = deepcopy(self.book)
            edit(changed)
            with self.assertRaises(ValueError):
                audit._receipts(changed, SEED)
        self.assertFalse(audit._shared(changed["histories"], 1, (1, 1, 1, 1)))
