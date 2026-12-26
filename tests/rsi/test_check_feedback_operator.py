"""Hand-computable numerical fixtures. No policy implementation or study data."""
from copy import deepcopy
from hashlib import sha256
import json
import unittest

from scripts.evidence_lab import check_feedback_operator as audit


NAMES = ("reject", "accept", "rollback")
EMPTY = dict.fromkeys(NAMES)
GOOD = {k: [1, 100, 1000, 1, 0, 0] for k in NAMES}
# Exactly 1,000 bp is insufficient for a strict threshold of 1,000.
UNCHANGED = {k: [1, 100, 1000, 1, 1000, 0] for k in NAMES}


def records(inverted=False):
    """By construction, for each branch the first case benefits and the second loses."""
    h = -500 if inverted else 500
    return [(h, 0, 1000, 0), (-h, 0, -1000, 0),
            (h, 1000, 0, -1000), (-h, 1000, 0, 1000),
            (h, 1000, -1000, 1000), (-h, 1000, -1000, -1000)]


def batch(program, inverted):
    # Baseline pair losses by branch are 1000, 1000 and 3000 bp.
    changing = program == GOOD
    gain = (1000 if not inverted else -1000) if changing else 0
    vector = [2, int(changing), int(gain > 0), int(gain < 0), max(gain, 0), max(-gain, 0)]
    return dict(loss=384*(5000-3*gain), branches={k: [384*v for v in vector] for k in NAMES})


def development():
    batches = [records()*384]*15
    batches[6] = records(True)*384
    histories = {}
    for p in range(1, 13):
        parent = EMPTY
        path = histories[str(p)] = []
        for g, (offer, action) in enumerate(((UNCHANGED, "initialize"), (GOOD, "accept"),
                                             (UNCHANGED, "rollback"), (UNCHANGED, "reject"),
                                             (None, "failed")), 1):
            if p == 12 and g == 1:
                offer, action = None, "failed"
            old = [batch(parent, g == 3 and i == 0) for i in range(3)]
            trial = [batch(offer or parent, g == 3 and i == 0) for i in range(3)]
            savings = [a["loss"]-b["loss"] for a, b in zip(old, trial)]
            retained = offer if action in ("initialize", "accept") else parent
            path.append(dict(before=parent, proposal=offer, error=None if offer else "timeout",
                             action=action, retained=retained, old=old, trial=trial,
                             savings=savings, slot=f"g{g}-p{p}"))
            parent = retained
    return histories, records()*960, {c: batches for c in range(1, 13)}


def shuffled_switches(path, name, count):
    # Each within-branch sequence alternates +1000 for positive h and -1000 for negative h.
    keys = [(sha256(f"vf-operator-permute-v1|{path}|{name}|{i}".encode("ascii")).hexdigest(), i)
            for i in range(count)]
    permuted = [1 if i % 2 == 0 else -1 for _, i in sorted(keys)]
    return {True: sum(permuted[::2]) > 0, False: sum(permuted[1::2]) > 0}


def total(rows, method, g, shuffled):
    cost = 0
    for i, (h, x, y, z) in enumerate(rows):
        branch = NAMES[(i % 6)//2]
        initial = {"reject": 0, "accept": y+z, "rollback": y}[branch]
        if method == "all":
            value = y+z
        elif method == "none":
            value = 0
        elif method == "prior4":
            value = (y+(z if x+y+4*h > 0 else 0)) if x+4*h > 0 else 0
        else:
            learned = (method == "empirical" or method == "install" and g == 2
                       or method not in ("empty", "install") and g >= 2)
            switch = shuffled[branch][h > 0] if method in ("shuffled", branch) else h > 0
            value = initial+(1000 if i % 2 == 0 else -1000)*int(learned and switch)
        cost += max(y, 0)+max(z, 0)-value
    return cost/(80*200)


def external():
    histories, _, _ = development()
    adaptation = records()*666+records()[:4]
    rows = [(records(flag)*14)[:80] for flag in (False, True)]
    groups = rows*100
    losses = {method: {} for method in ("aligned", "shuffled", "reject", "accept", "rollback",
                                        "empty", "empirical", "prior4", "all", "none", "install")}
    for path in histories:
        shuffled = {k: shuffled_switches(path, k, 1332 if k == "rollback" else 1334) for k in NAMES}
        for method in losses:
            losses[method][path] = [[total(row, method, g, shuffled) for row in rows]*100 for g in range(6)]
    return histories, adaptation, groups, losses


class IndependentFeedback(unittest.TestCase):
    def test_numeric_reconstruction_including_tied_rollback_and_failure(self):
        data = development()
        output = audit.verify_development(*data)
        self.assertEqual(json.loads(json.dumps(output)), output)
        self.assertEqual(output["actions"], dict(initialize=11, accept=12, rollback=12, reject=12, failed=13))
        self.assertEqual(output["failure_types"], {"timeout": 13})
        self.assertEqual((output["assessments"], output["branch_rows"]), (360, 1080))
        self.assertEqual(output["adaptation"], dict.fromkeys(NAMES, 1920))

    def test_malformed_delivery_temporal_and_raw_stats(self):
        for field, value in (("action", "accept"), ("savings", [0]*3), ("retained", EMPTY),
                             ("slot", "g3-p2"), ("error", "timeout")):
            histories, adaptation, blocks = development()
            histories["1"][2][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.verify_development(histories, adaptation, blocks)
        histories, adaptation, blocks = development()
        histories["1"][0]["trial"][2]["branches"]["reject"][4] += 1
        with self.assertRaisesRegex(ValueError, "Branch counts"):
            audit.verify_development(histories, adaptation, blocks)
        histories, adaptation, blocks = development()
        histories["1"][0]["proposal"] = dict(UNCHANGED, reject=[16, 25, 1000, 1, 0, 0])
        with self.assertRaisesRegex(ValueError, "Invalid reject"):
            audit.verify_development(histories, adaptation, blocks)

    def test_backoff_drops_highest_active_bit_and_stops_at_first_supported_cell(self):
        spec = [1+8+64, 25, 1000, 2, 0, 1]
        examples = [((25, 1000, 0), 2), ((25, 1000, -2000), 3),
                    ((25, 2000, 0), -9), ((25, 2000, 0), 1),
                    ((25, 3000, 0), 30)]
        table = audit._table(spec, examples)
        self.assertTrue(audit._switch(spec, table, (25, 1000, 0)))
        self.assertFalse(audit._switch(spec, table, (25, 2000, 0)))
        self.assertTrue(audit._switch(spec, table, (-25, 5000, 0)))
        strict = spec[:-1]+[0]
        self.assertFalse(audit._switch(strict, audit._table(strict, examples), (25, 1000, 0)))
        full = [127, 100, 1000, 3, 0, 1]
        self.assertEqual(audit._key(full, (-999, 0, 9000)), (-1, 5, 0, 0, 1, 5, 1))
        self.assertEqual(audit._key(full, (99, 1000, -1000)), (1, 0, 1, 1, -1, 1, 0))

    def test_refusal_uses_original_review_no_second_correction(self):
        self.assertEqual(audit._observation(100, -1000, 1000, -4000), ("reject", (100, -1000, 0), 1000, 1000))
        self.assertEqual(audit._observation(100, -1000, 2000, -4000), ("reject", (100, -1000, 0), -2000, 2000))

    def test_full_external_against_hand_computed_permutations_and_fixed_controls(self):
        data = external()
        result = audit.verify_external(*data)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual(result["verified_losses"], 11*12*6*200)
        self.assertEqual(result["permutations"], 36)
        self.assertEqual(result["adaptation"], dict(reject=1334, accept=1334, rollback=1332))
        for name in NAMES:
            self.assertEqual(result["support"][name], dict(positive=200, negative=200))
        losses = data[-1]
        self.assertNotEqual(losses["aligned"]["1"][5], losses["install"]["1"][5])
        for method in ("shuffled", *NAMES):
            self.assertNotEqual(losses["aligned"], losses[method])

    def test_external_detects_one_bad_cell_including_failure_carry(self):
        histories, context, groups, losses = external()
        for method, path, g in (("install", "12", 5), ("accept", "2", 3), ("empirical", "1", 0)):
            tampered = deepcopy(losses)
            tampered[method][path][g][199] += 1/(200*80)
            with self.subTest(method=method), self.assertRaisesRegex(ValueError, "Loss mismatch "+method):
                audit.verify_external(histories, context, groups, tampered)
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            audit.verify_external(histories, context, groups[:-1], losses)
        with self.assertRaisesRegex(ValueError, "Malformed"):
            audit.verify_external(histories, context[1:], groups, losses)


if __name__ == "__main__":
    unittest.main()
