"""Hand-computed scenarios and fabricated archives for the withdrawal auditor."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if Path(__file__).with_name("check_withdrawal.py").is_file():
    import check_withdrawal as audit
else:
    from scripts.evidence_lab import check_withdrawal as audit


ALWAYS = dict(audit.G0, cuts=[-10001]*9)
NEVER = dict(audit.G0, gate=10000)


def write(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    data = json.dumps(value).encode()
    path.write_bytes(data)
    return sha256(data).hexdigest()


def synthetic(root):
    base = root/"docs/rsi"
    anchor = audit.BANK[2]
    menu = [w for w in audit.BANK if w != anchor]
    write(base/"decision-memory/dispatch.json", dict(design=dict(anchor=anchor, menu=menu)))
    old = {}
    for c in audit.CHAINS:
        past = [{}]
        for g in range(2, 5):
            fail = (g, c) == (2, 5)
            past.append(dict(slot=f"g{g}-c{c}-truth", before=NEVER,
                             proposal=None if fail else ALWAYS if g == 2 else audit.G0,
                             error="timeout" if fail else None, action="reject"))
        old[f"{c}-truth"] = past
    hashes = {k: write(base/"attribution-study"/k, dict(histories=old) if k == "decisions.json" else {})
              for k in audit.HISTORY}
    paths = {}
    for tag in audit.TAGS:
        rules = [audit.G0, ALWAYS, NEVER, audit.G0, NEVER, ALWAYS]
        if tag.endswith("-replay"):
            rules[3], rules[5] = ALWAYS, NEVER
        if tag.endswith("-state"):
            rules[5] = audit.G0
        paths[tag] = [dict(before=dict(rule=rules[g-1]), after=dict(rule=rules[g])) for g in range(1, 6)]
    write(base/"decision-memory/decisions.json", dict(histories=paths))
    raw, rows = [], []
    for t in (43, 12):
        pools = []
        for j in range(9):
            pool = []
            for i in range(20):
                ranks = [(i+(t+j)*k) % 20+1 for k in range(5)]
                points = ((i+2*j+t) % 7) % 3*5000
                pool.append([*ranks, points, 10000 if points == 10000 else 0])
            pools.append(pool)
        raw.append(dict(topic=t, pools=pools))
        rows.append(dict(topic=t, graded=[audit.pool_scores(p, [anchor, *menu], False) for p in pools],
                         strict=[audit.pool_scores(p, [anchor, *menu], True) for p in pools]))
    target = base/"withdrawal-study"
    write(root/"numeric.json", dict(rows=raw, meta={}))
    write(target/"panel.json", dict(rows=rows, meta={}))
    results = {k: audit.reconstruct(rows, audit.changes(old), audit.checkpoints(paths), k)
               for k in ("graded", "strict")}
    results["strict"]["panels"]["1-record"][2][0]["other"] = 10
    results["graded"]["contrasts"]["end_state"]["interval"] = [-2, 1]
    write(target/"results.json", results)
    return hashes, results, raw


class Withdrawal(unittest.TestCase):
    def test_document_order_and_rounding(self):
        pool = [[i+1, 20-i, i+1, i+1, i+1, 5000*(i < 10), 1000*(i < 10)] for i in range(20)]
        weights = [[1, 0, 0, 0, 0], [0, 1, 0, 0, 0], [1, 1, 0, 0, 0]]
        self.assertEqual(audit.pool_scores(pool, weights, False), [5000, 0, 2500])
        self.assertEqual(audit.pool_scores(pool, weights, True), [1000, 0, 500])
        pool[0][5] += 5
        self.assertEqual(audit.pool_scores(pool, weights[:1], False), [5000])
        pool[0][5] += 10
        self.assertEqual(audit.pool_scores(pool, weights[:1], False), [5002])
        pool[1][0] = pool[0][0]
        with self.assertRaisesRegex(ValueError, "ranking"):
            audit.pool_scores(pool, weights, False)

    def test_stable_boundary_tie(self):
        pool = [[i+1, i+1, i+1, i+1, i+1, 10000*(i == 9), 0] for i in range(20)]
        pool[9][1], pool[10][1] = 11, 10
        self.assertEqual(audit.pool_scores(pool, [[1, 1, 0, 0, 0]], False), [1000])
        pool.reverse()
        self.assertEqual(audit.pool_scores(pool, [[1, 1, 0, 0, 0]], False), [0])

    def test_gain_rounded_after_90_comparisons(self):
        before = audit.rule_key(NEVER)
        replacement = audit.rule_key(dict(audit.G0, gate=0, carry=100))
        pairs = [(before, replacement), (before, before), (replacement, before)]
        for loss, expected in ((45, 0), (135, -2), (225, -2)):
            values = [[5000]*16 for _ in range(3)]
            values[0][1] += 1
            values[2][1] -= loss
            self.assertEqual(audit.period_gains(values, pairs), [expected, 0, -expected])

    def test_regret_and_withdrawal_sign(self):
        gains = [[-200], [100], [100]]
        self.assertEqual(audit.totals(audit.rule_key(audit.G0), gains), (1200, 800, -400))
        self.assertEqual(audit.totals(audit.rule_key(ALWAYS), gains), (800, 400, 0))
        self.assertEqual(audit.totals(audit.rule_key(NEVER), gains), (800, 400, 0))
        self.assertFalse(audit.accept(audit.rule_key(dict(ALWAYS, gate=100)), 100, 200))
        self.assertFalse(audit.accept(audit.rule_key(audit.G0), -50, 50))

    def test_acceleration_sign_and_scaling(self):
        scale = 2*6*18*200
        losses = {}
        for tag in audit.TAGS:
            order = [0, 1, 2, 5, 4, 3] if tag.endswith("-record") else [0, 4, 3, 2, 1, 6]
            losses[tag] = [v*scale for v in order]
        results = audit.estimates(losses, 2)
        self.assertEqual(results["end_replay"]["pp"], 3)
        self.assertEqual(results["accel_state"]["pp"], (10-1-3)-(4-4-6))

    def test_history_and_raw_scores(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            hashes, results, raw = synthetic(root)
            with patch.object(audit, "HISTORY", hashes):
                path = root/"numeric.json"
                self.assertEqual(audit.verify(root, path)["raw_documents"], 2*9*20)
                self.assertIsNone(audit.verify(root)["raw_documents"])
                for topic in results["graded"]["gains"]:
                    for gains in topic:
                        self.assertEqual(gains[4], 0)
                        self.assertEqual(gains[0], gains[1])
                raw[0]["pools"][0][0][5:] = [1234, 0]
                raw[0]["pools"][0][0][0], raw[0]["pools"][0][17][0] = 18, 1
                write(path, dict(rows=raw))
                with self.assertRaisesRegex(ValueError, "Raw topic"):
                    audit.verify(root, path)
                write(root/"docs/rsi/attribution-study/locked.json", dict(changed=True))
                with self.assertRaisesRegex(ValueError, "Historical input"):
                    audit.verify(root)

    def test_result_tampering(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            hashes, results, _ = synthetic(root)
            output = root/"docs/rsi/withdrawal-study/results.json"
            with patch.object(audit, "HISTORY", hashes):
                for label, area, key in (("graded", "panels", "loss_pp"), ("strict", "panels", "final_pp"),
                                         ("graded", "panels", "withdraw_pp"), ("strict", "contrasts", "pp")):
                    node = (results[label][area]["4-empirical"][4][0] if area == "panels"
                            else results[label][area]["accel_replay"])
                    previous = node[key]
                    node[key] += .01
                    write(output, results)
                    with self.assertRaisesRegex(ValueError, key+" differs"):
                        audit.verify(root)
                    node[key] = previous
                results["graded"]["gains"][0][0][0] = True
                write(output, results)
                with self.assertRaisesRegex(ValueError, "gains"):
                    audit.verify(root)


if __name__ == "__main__":
    unittest.main()
