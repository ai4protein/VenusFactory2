"""Synthetic delivery and labeling contract tests. No model calls."""
import json
import unittest
from unittest.mock import patch
from copy import deepcopy
import writer
from brief import decode, FIELDS, prompt
from rounds import G0, ARMS, Versions, acquire, replay, sha, trace


def synthetic():
    rows = [[i,7-i,i,7-i,i,7-i,i%2] for i in range(8)]
    return [[[deepcopy(rows) for _ in range(4)] for j in range(8)] for i in range(4)]


def deliveries(cache):
    def send(jobs):
        block = []
        for name, body, fields, parser in jobs:
            assert fields == FIELDS
            skip = name == "step-2-1-linked"
            sample = dict(sample="1", edit="x", gate="g", hypothesis="a", falsifier="b")
            row = dict(case=name, request=sha(body.encode()), requested="gpt-6.3-astra",
                       effort="ultra", status="invalid_expression" if skip else "valid",
                       rule=None if skip else parser(sample))
            block.append(row)
        cache.extend(block)
        return block
    return send


class Routing(unittest.TestCase):
    def test_syntax(self):
        base = G0.export()
        self.assertEqual(decode({k:json.dumps(v) for k,v in base.items()}), base)
        self.assertEqual(decode(dict(sample="1", edit="x", gate="g"))["edit"], "x")
        for value in ["", "j", "x", "1,2", "NaN", "1e900", "0.0000001"]:
            with self.assertRaises(ValueError):
                decode(dict(sample=value, edit="x", gate="g"))

    def test_blind(self):
        self.assertIn("No numerical examples", prompt(G0, []))
        rows = synthetic()[0][0]
        a = acquire(G0, Versions(), rows, 2, 14, verify=True)
        data = deepcopy(rows)
        for i,r in enumerate(a[0].readings):
            for j,line in enumerate(data[i]):
                if j not in r.request.pair:
                    line[-1] = None
        b = acquire(G0, Versions(), data, 2, 14, verify=True)
        self.assertEqual(trace(a[0]), trace(b[0]))
        self.assertEqual(a[1:], b[1:])
        end, candidate, stats = replay(G0, Versions(), a[0].readings, 2)
        self.assertEqual((end,candidate,stats), (a[1],a[0].candidate,a[2]))

    def test_authenticate(self):
        requests, observed = [], []
        with patch.object(writer, "history", synthetic):
            paths = writer.run(deliveries(requests), observed.append)
            self.assertEqual([len(requests),len(observed),len(paths)], [36,36,9])
            self.assertEqual(paths[3]["status"][1], "invalid_expression")
            self.assertEqual(paths[3]["programs"][1],paths[3]["programs"][2])
            self.assertEqual(writer.reconstruct(requests, observed), paths)
            for i in range(0,36,3):
                self.assertEqual({v["case"].split("-")[-1] for v in requests[i:i+3]}, set(ARMS))
            altered = deepcopy(requests)
            altered[0]["request"] = "0"*64
            with self.assertRaises(ValueError):
                writer.reconstruct(altered, observed)
            observed[0]["exposures"][0]["flipped"] += 1
            with self.assertRaises(ValueError):
                writer.reconstruct(requests, observed)
