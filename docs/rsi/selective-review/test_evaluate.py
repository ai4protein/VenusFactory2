"""End-to-end synthetic tests without network, model calls or real records."""
import json
from pathlib import Path
from random import Random
import tempfile
import unittest

import evaluate
from rounds import pack, save, sha, G0, ARMS


def documents(seed, n):
    rng = Random(seed)
    pools = []
    for _ in range(n):
        rows = zip(*(rng.sample(range(8), 8) for _ in range(6)))
        pools.append([list(row)+[rng.randrange(2)] for row in rows])
    return pools


def programs():
    revised = dict(sample=["add", 2, "u"], edit=["sub", "x", "e"], gate=["sub","g","w"])
    return [dict(line=i, arm=a, programs=[G0.export()]+[revised]*4,
                 status=["valid"]*4) for i in range(3) for a in ARMS]


def source(folder):
    code = evaluate.transfer.PIN
    log = pack(dict(source="bc6", state="begin")) + b"\n"
    log += pack(dict(source="bc6", state="received", checksum=code)) + b"\n"
    (folder/"transfer.jsonl").write_bytes(log)
    groups = dict(support=[documents(i,10) for i in range(32)],
                  target=[documents(i+50,4) for i in range(32)])
    flow = dict(archive=code, episodes=32, pools_per_episode=dict(support=10, target=4),
                allocated=dict(fit=1024, support=2560, target=1024),
                documents=dict(training=4082, test=1427), order="vf-transfer-2/",
                unused=dict(support=498, target=403), removed=dict(training={}, test={}),
                capacity=dict(support=38, target=44), retained=dict(training=4082, test=1427),
                positives=dict(fit=512, **{k:sum(r[6] for row in vs for batch in row for r in batch)
                                         for k, vs in groups.items()}))
    frozen = dict(archive=code, panel=save(folder/"transfer.json", groups),
                  events=sha(log), flow=save(folder/"flow.json", flow))
    return save(folder/"transfer.lock", frozen), groups


class Audit(unittest.TestCase):
    def test_projection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            digest, groups = source(root)
            self.assertEqual(evaluate.projection(root, digest), groups)
            groups["target"][0][0][0][-1] = 3
            panel = pack(groups)
            (root/"transfer.json").write_bytes(panel)
            lock = json.loads((root/"transfer.lock").read_bytes())
            seal = pack(dict(lock, panel=sha(panel)))
            (root/"transfer.lock").write_bytes(seal)
            for signature in (digest, sha(seal)):
                with self.assertRaises(ValueError):
                    evaluate.projection(root, signature)

    def test_local_independent_oracle(self):
        expected = Path(__file__).resolve().parent
        self.assertEqual(Path(evaluate.trial.independent.__file__).resolve().parent, expected)
        self.assertEqual(Path(evaluate.meter.adapter.__file__).resolve().parent,
                         expected.parent/"catalog-review")

    def test_revisions(self):
        rows = evaluate.changes(programs())
        self.assertEqual(len(rows), 9)
        for path in rows:
            first, second, *_ = path["steps"]
            self.assertEqual(first["changed"], ["sample","edit","gate"])
            self.assertEqual(first["references"], dict(edit=["e"], gate=["w"]))
            self.assertEqual(second["changed"], [])

    def test_synthetic_run(self):
        inputs = dict(support=[documents(100,10)], target=[documents(101,4)])
        episode, = evaluate.replay(inputs, programs(), 1)
        self.assertEqual(len(episode), 8)
        for rep in episode:
            for path in rep["paths"].values():
                for i, cube in enumerate(path["mix"]):
                    self.assertEqual(cube[0],path["linked"][i]["yield_hits"])
                    self.assertEqual(cube[-1],path["linked"][i+1]["yield_hits"])
        with self.assertRaises(ValueError):
            evaluate.replay(inputs, programs(), 0)
