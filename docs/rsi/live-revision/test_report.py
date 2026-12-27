"""Guard the denominators and mechanism counts used in the study report."""
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
import unittest

from diagnostics import decode


def load(name):
    return json.loads(Path(__file__).with_name(name + ".json").read_bytes())


class Report(unittest.TestCase):
    def test_replacement_opportunities(self):
        paths = load("pilot")["paths"]
        unique = {}
        after = []
        times = []
        for data in paths.values():
            changed = False
            for g, row in enumerate(data["path"], 1):
                # A copied first call must also have identical scores and decisions.
                key = row["slot"]
                # Only the reassigned branch documents the mapping of the next report.
                event = {k: v for k, v in row.items() if k != "mapping"}
                self.assertEqual(unique.setdefault(key, event), event)
                if changed:
                    after.append(tuple(map(Q, row["offers"])))
                if row["incumbent"] != row["installed"]:
                    self.assertFalse(changed)
                    self.assertEqual(row["action"], "A")
                    times.append(g)
                    changed = True
            self.assertTrue(changed)
        self.assertEqual(Counter(times), {2: 6, 3: 3})
        self.assertEqual(len(after), 24)
        self.assertEqual(sum(b == c == 0 for x, y, b, c in after), 20)
        self.assertFalse(any(max(b, b+c) > 0 for x, y, b, c in after))
        self.assertEqual(len(unique), 39)
        self.assertEqual(Counter(r["action"] for r in unique.values()), dict(A=9, W=25, R=5))
        withdrawals = [Q(row["offers"][3]) for row in unique.values() if row["action"] == "W"]
        self.assertEqual(sum(c == 0 for c in withdrawals), 23)
        self.assertEqual(sum(c < 0 for c in withdrawals), 2)
        changes = []
        for row in unique.values():
            new, old = (decode(row["decisions"][k]) for k in ("self", "initial"))
            if new.action != old.action:
                self.assertNotEqual(new.action, "A")
                changes.append(new.gain - old.gain)
        self.assertEqual(sorted(round(float(x), 3) for x in changes), [0, 0, 0, 0.145])

    def test_reset_and_full_memory(self):
        transfer = load("lag_transfer")
        paths = transfer["paths"]
        for mode, r, withdrawn, errors in (
            ("cold", 1, [8, 8, 8], 6), ("cold", 3, [44, 6, 40], 61),
            ("full", 1, None, 3), ("full", 3, None, 10)
        ):
            total = 0
            for i in range(3):
                path = paths[str(i) + "-linked"]
                self.assertEqual(len(set(path[3:])), 1)
                scores = [p["rules"][path[r]]["results"][mode]["losses"]
                          for p in transfer["panels"]]
                counts = Counter("".join(s["actions"] for s in scores))
                self.assertEqual(sum(counts.values()), 64)
                total += sum(s["premature"] for s in scores)
                if withdrawn is not None:
                    self.assertEqual(counts["W"], withdrawn[i])
                    if r == 3 and i != 1:
                        self.assertEqual(counts["A"], 0)
            self.assertEqual(total, errors)
