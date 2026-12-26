"""Purely synthetic fork schedules, manual losses and deterministic sign fixtures."""
from copy import deepcopy
from unittest import TestCase

from scripts.evidence_lab import check_operator_forks as audit


ACTIONS = ("reject", "accept", "rollback")
EMPTY = dict.fromkeys(ACTIONS)
SIGN = {k: [1, 100, 1000, 20, 0, 0] for k in ACTIONS}
HIGH = {k: [1, 100, 1000, 20, 1000, 0] for k in ACTIONS}


def fixture():
    # Gains for the original branches are +3000, +1000, +1000 and -1000.
    # The high threshold changes only the first. The sign table changes the
    # first three. The last group's costs are zero regardless of the rule.
    batch = [(500, 0, 1000, 2000), (500, 1000, 0, -1000),
             (500, 1000, -1000, 1000), (-500, 0, -1000, 0)]
    adaptation = batch * 1000
    groups = [batch*20 for _ in range(199)] + [[(0, 0, 0, 0)]*80]
    parents = {str(i): deepcopy(EMPTY if i == 1 else HIGH) for i in range(1, 13)}
    data = dict(results={}, usage={}, parents=parents)
    costs = {k: {} for k in ("paired", "mixed", "pooled", "parent", "empirical")}
    for i in range(1, 61):
        parent = str((i-1) % 12+1)
        unchanged = 120000 if parent == "1" else 60000
        raw = dict(parent=unchanged, empirical=20000)
        for arm, rule, value in (("paired", SIGN, 20000), ("mixed", HIGH, 60000),
                                 ("pooled", SIGN, 20000)):
            slot = f"p{i:02}-{arm}"
            error = "timeout" if slot in ("p01-paired", "p60-mixed", "p60-pooled") else None
            data["results"][slot] = dict(packet=i, arm=arm, parent=parent, error=error,
                                         proposal=None if error else deepcopy(rule))
            data["usage"][slot] = dict(error=error)
            raw[arm] = unchanged if error else value
        for arm, value in raw.items():
            costs[arm][str(i)] = [value]*199+[0]
    return data, adaptation, groups, costs


class ForkAuditTests(TestCase):
    def test_manual_costs_and_parent_fallback(self):
        summary = audit.verify(*fixture())
        self.assertEqual(summary["verified_losses"], 60000)
        self.assertEqual(summary["groups"], 200)
        self.assertEqual(summary["complete_triples"], 58)
        self.assertEqual(summary["deliveries"], dict(paired=59, mixed=59, pooled=59))
        expected = dict(parent=120000*5+60000*55, empirical=20000*60, paired=20000*59+120000,
                        mixed=60000*60, pooled=20000*59+60000)
        for key, value in expected.items():
            self.assertEqual(summary["means"][key], value*199/(60*200*16000))
            if key != "paired":
                self.assertEqual(summary["savings"][key], (value-expected["paired"])*199/(60*200*16000))
        self.assertEqual(set(summary["randomization"]), {"mixed", "pooled"})
        self.assertLess(summary["randomization"]["mixed"]["p"], .025)
        self.assertEqual(summary["randomization"]["pooled"]["p"], 1)

    def test_ordered_signed_sum_tables(self):
        values = [i-17 for i in range(60)]
        lookup = audit._sign_blocks(values)
        for mask in (0, 1, 1 << 59, (1 << 60)-1, 0x034ff1a0430be12):
            direct = sum(-v if mask & (1 << i) else v for i, v in enumerate(values))
            value = sum(block[(mask >> (12*j)) & 4095] for j, block in enumerate(lookup))
            self.assertEqual(value, direct)
        with self.assertRaises(ValueError):
            audit._sign_blocks(values[:-1])

    def test_exact_ties_including_first_and_last_packet(self):
        # Independent bit-string counts for SHA-256 digest bits 0, 31 and 59.
        # Equal unit contrasts reach the observed magnitude only when all
        # nonzero entries get the same sign, in either direction.
        a = [int(i in (0, 31, 59)) for i in range(60)]
        b = [int(i in (0, 59)) for i in range(60)]
        tests = audit._randomization(dict(mixed=a, pooled=b, all_zero=[0]*60))
        for key, count in (("mixed", 16521), ("pooled", 32966), ("all_zero", 65535)):
            self.assertEqual(tests[key], dict(count=count, draws=65535, p=(count+1)/65536))

    def test_rejects_invalid_schedule(self):
        data, adaptation, groups, costs = fixture()
        for field, value in (("packet", True), ("arm", "mixed"), ("parent", "2"),
                             ("proposal", SIGN), ("error", None)):
            changed = deepcopy(data)
            changed["results"]["p01-paired"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.verify(changed, adaptation, groups, costs)
        data["usage"].pop("p60-pooled")
        with self.assertRaises(ValueError):
            audit.verify(data, adaptation, groups, costs)

    def test_rejects_unobservable_features_or_missing_proposal(self):
        data, adaptation, groups, costs = fixture()
        event = data["results"]["p01-mixed"]
        event["proposal"]["reject"][0] = 16
        with self.assertRaises(ValueError):
            audit.verify(data, adaptation, groups, costs)
        event["proposal"] = None
        with self.assertRaises(ValueError):
            audit.verify(data, adaptation, groups, costs)
        event["proposal"] = HIGH
        data["parents"]["1"] = dict(EMPTY, reject=[1, 100, 1000, 20, 0, 0])
        with self.assertRaises(ValueError):
            audit.verify(data, adaptation, groups, costs)

    def test_rejects_missing_groups_or_costs(self):
        data, adaptation, groups, costs = fixture()
        with self.assertRaises(ValueError):
            audit.verify(data, adaptation[:-1], groups, costs)
        with self.assertRaises(ValueError):
            audit.verify(data, adaptation, groups[:-1], costs)
        costs["empirical"].pop("60")
        with self.assertRaises(ValueError):
            audit.verify(data, adaptation, groups, costs)

    def test_rejects_rescaling_and_wrong_failure_fallback(self):
        data, adaptation, groups, costs = fixture()
        row = costs["paired"]["1"]
        for wrong in (20000, 7.5, 120000.0):
            row[0] = wrong
            with self.assertRaisesRegex(ValueError, "packet 1, arm paired, group 1"):
                audit.verify(data, adaptation, groups, costs)
        row[0] = 120000
        costs["empirical"]["60"][-1] = False
        with self.assertRaisesRegex(ValueError, "packet 60, arm empirical, group 200"):
            audit.verify(data, adaptation, groups, costs)
