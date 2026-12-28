"""Token telemetry tests. No subprocess, model request or private receipt."""
from concurrent.futures import ThreadPoolExecutor
import json
from types import SimpleNamespace
import unittest

from evolve import adapter
from provenance import annotate, check


class Counters(unittest.TestCase):
    def test_parallel(self):
        meter = adapter.runtime()
        before = meter.delivery._Turn

        def fake(worker,usage,unused):
            turn = worker.delivery._Turn()
            for event in usage:
                turn.observe(json.dumps(dict(type="turn.completed",usage=event)),0.2)
            row = dict(exit=0,problems=[])
            turn.finalize(row,())
            worker.verify(row)
            return dict(usage={k:row[k] for k in adapter.COUNTS})
        local = SimpleNamespace(deliver=fake)
        example = dict(input_tokens=4,output_tokens=8)
        cases = [[example],[dict(example,total_tokens=12)],[],[{}],
                 [dict(total_tokens=0)], [dict(example,total_tokens=1)]]
        expected = ["summed","reported","unknown","unknown","reported","unknown"]
        with annotate(local,meter), ThreadPoolExecutor(3) as pool:
            results = list(pool.map(lambda u:local.deliver(meter,u,None),cases*2))
        self.assertEqual([r["total_source"] for r in results],expected*2)
        self.assertIs(local.deliver,fake)
        self.assertIs(meter.delivery._Turn,before)

    def test_invalid(self):
        for x,y,z,kind in [(1,1,3,"reported"),(1,1,2,"unknown"),(None,1,2,"summed"),
                           (None,None,None,"reported"),(0,0,0,"bad")]:
            with self.assertRaises(ValueError):
                check(dict(input_tokens=x,output_tokens=y,total_tokens=z),kind)
