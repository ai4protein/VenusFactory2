from copy import deepcopy
from datetime import datetime, timezone
from unittest import TestCase

from availability import pack, sha
import access_charges as audit
import practice_access as sim


class Receipts(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = sim.exercise(1, sim.fixture(1, [], None, sim.examples()))

    def test_valid(self):
        proof = audit.audit_round(1, *self.raw)
        self.assertEqual(proof["status"], dict(invalid_expression=1, valid=11))
        self.assertEqual(proof["tokens"], 12*283)
        self.assertEqual(self.raw[1]["charges"]["all"]["missing"]["cost_usd"], 12)
        self.assertEqual(self.raw[1]["charges"]["all"]["missing"]["total_tokens"], 0)

    def test_substitution(self):
        for kind in range(8):
            plan, raw, proof, settings, command = deepcopy(self.raw)
            first = raw["responses"][0]
            events = raw["events"]
            if kind == 0:
                first["usage"]["total_tokens"] += 1
            elif kind == 1:
                raw["charges"]["all"]["measured"]["input_tokens"] += 1
            elif kind == 2:
                first["receipt"] = raw["responses"][2]["receipt"]
            elif kind == 3:
                events[0]["cases"][0][0] = "other"
            elif kind == 4:
                first["rule"] = raw["responses"][1]["rule"]
            elif kind == 5:
                first["version"] = "other"
            elif kind == 6:
                events[1]["started"].pop()
            else:
                raw["responses"][1]["rule"]["rank"] = "1w"
            events[1]["responses"] = [sha(pack(r)) for r in raw["responses"][:3]]
            proof.update(ledger=sha(b"".join(map(pack, events))), records=sha(pack(raw)))
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                audit.audit_round(1, plan, raw, proof, settings, command)

    def test_time_and_budget(self):
        with self.assertRaises(ValueError):
            audit.audit_round(1, *self.raw, after=datetime.max.replace(tzinfo=timezone.utc))
        with self.assertRaises(ValueError):
            audit.audit_round(2, *self.raw)
        rows = deepcopy(self.raw[1]["responses"][:3])
        rows[0]["usage"]["total_tokens"] = None
        with self.assertRaisesRegex(ValueError, "delivery stopped"):
            sim.d.complete(rows)
