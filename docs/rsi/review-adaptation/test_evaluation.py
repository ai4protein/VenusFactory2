"""No network or archived examples are needed by these tests."""
from contextlib import redirect_stdout
from dataclasses import replace
from fractions import Fraction
import io
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from agent.scientist.evidence_lab.review_adaptation import expected
import bench
import corpus
import run_review


def samples():
    r = Random(601)
    return [(10000-i, tuple(r.randrange(2) for _ in range(4)),r.randrange(2)) for i in range(1280)]


def virtual():
    return corpus.layout(samples(), "hash", False)


class Inputs(unittest.TestCase):
    def test_identifiers_and_budget(self):
        rows = samples()
        with self.assertRaises(ValueError):
            corpus.layout(rows[:-1]+[rows[0]],"hash",False)
        with self.assertRaises(ValueError):
            corpus.layout(rows,"other",False)
        with self.assertRaises(ValueError):
            corpus.contrast(rows[:4],0,1)

    def test_orientation_and_packet_boundaries(self):
        rows = samples()
        k = corpus.ORDERED
        for mode in corpus.LAYOUTS:
            forward = corpus.layout(rows,mode,False)
            backward = corpus.layout(rows,mode,True)
            self.assertEqual(forward[1:],corpus.layout(rows[:160][::-1]+rows[160:],mode,False)[1:])
            for f,b in zip(forward,backward):
                for (a,c), panel in zip(k,f.strata):
                    reverse = b.strata[k.index((c,a))]
                    for first,second in zip(panel,reverse):
                        for w,v in zip(first,second):
                            self.assertEqual(w.gain,-v.gain)
                            self.assertEqual(w.shift,-v.shift)
                            self.assertEqual(w.disagreements,v.disagreements)

    def test_order_does_not_look_at_labels(self):
        rows = samples()
        for mode in corpus.LAYOUTS:
            a = corpus.layout(rows,mode,False)
            b = corpus.layout([(k,v,1-y) for k,v,y in rows],mode,False)
            for f, g in zip(a,b):
                clean = tuple(tuple(tuple(replace(w,gain=-w.gain) for w in row)
                                    for row in panel) for panel in f.strata)
                self.assertEqual(clean,g.strata)

    def test_training_only(self):
        fixture = io.BytesIO()
        with ZipFile(fixture,"w") as z:
            z.writestr(corpus.TRAIN, b"invalid size")
            z.writestr("unused", b"never read")
        payload = fixture.getvalue()
        with patch.object(corpus,"build_opener") as op, patch.object(ZipFile,"read") as fetch:
            response = op.return_value.open.return_value.__enter__.return_value
            response.url, response.status = corpus.URL, 200
            response.read.return_value = payload
            with self.assertRaises(ValueError):
                corpus.fetch()
            with patch.object(corpus,"ZIP",corpus.digest(payload)), self.assertRaises(ValueError):
                corpus.fetch()
            fetch.assert_not_called()

    def test_untouched_reserve(self):
        def item(i):
            ans = {"id": str(i),"passages":[{"text": str(i), "infons":{"type":key}}
                                             for key in ("title","abstract")]}
            return ans
        docs = [item(i) for i in range(4080)]
        rows = corpus.prepare(docs)
        for n, (_, _, _, row) in enumerate(rows[:2480]):
            row["infons"] = {"relevant": "yes" if n<501 or 1200<=n<1725 else "no"}
        self.assertEqual(len(corpus.classify(docs)),1280)

    def test_failure_is_logged(self):
        with TemporaryDirectory() as path, patch.object(corpus,"fetch",side_effect=ValueError("private")):
            with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
                run_review.run(Path(path))
            text = (Path(path)/"attempts.jsonl").read_text()
            self.assertEqual([json.loads(line)["status"] for line in text.splitlines()],["start","failed"])
            self.assertNotIn("private",text)


class Evaluation(unittest.TestCase):
    def test_disjoint(self):
        packets = virtual()
        for fold in range(4):
            histories, panels = bench.partitions(packets,fold)
            self.assertEqual(len(panels),12)
            self.assertEqual(len({h.key for _, h in histories}),6)
            for past, h in histories:
                self.assertEqual({p.key for p in (*past,h)},set(range(8))-{2*fold,2*fold+1})
        with self.assertRaises(ValueError):
            bench.partitions(packets[:-1]+(packets[0],),0)
        with self.assertRaises(ValueError):
            bench.partitions((replace(packets[0],slots=6),)+packets[1:],0)

    def test_exact_margins(self):
        _,panels = bench.partitions(virtual(),1)
        score = bench.scorer(panels)
        weights = (bench.ZERO,)*3
        self.assertEqual(score(weights),sum(expected(p,weights) for p in panels))
        self.assertEqual(bench.DENOMINATOR,1440)
        self.assertEqual(len(bench.BROKEN),9)
        self.assertEqual(bench.ASSIGNMENTS[0], (0,1,2,3))

    def test_two_gate_orders_sum(self):
        _,panels = bench.partitions(virtual(),2)
        score = bench.scorer(panels)
        a,b = (1,0,-1),(0,2,1)
        u = bench.decompose(score,a,b,(0,1,2))
        v = bench.decompose(score,a,b,(2,1,0))
        self.assertEqual(sum(u),sum(v))
        self.assertEqual(sum(u),score((b,)*3)-score((a,)*3))

    def test_trajectory_and_recount(self):
        orders,panels = bench.partitions(virtual(),0)
        path = bench.series(*orders[0],bench.scorer(panels[:1]))
        self.assertEqual(path["path"][0]["full"],path["path"][0]["constant"])
        diff = path["path"][-1]["full"][0]-path["path"][0]["full"][0]
        self.assertEqual(sum(path["forward"]),diff)
        _, rev = bench.partitions(corpus.layout(samples(), "hash",True),0)
        # Reversing every comparison negates the uniform rule. Use the
        # corresponding reversed stratum, which has the opposite key.
        reverse = bench.series(*orders[0],bench.scorer((rev[corpus.ORDERED.index((1,0))],)))
        trial = {k+s:[v]*4 for k in corpus.LAYOUTS for s,v in (("",path),("_reverse",reverse))}
        output = run_review.scaled(bench.summarize(trial))
        obj = dict(zip=corpus.ZIP,sources=run_review.inputs(),folds=trial,per100=output)
        self.assertEqual(run_review.recalculate(run_review.wire(obj)),output)
        with self.assertRaises(ValueError):
            run_review.validate({"hash":[path]*4})
        output["signal"] = not output["signal"]
        with self.assertRaises(ValueError):
            run_review.recalculate(run_review.wire(obj))

    def test_assignment_averages(self):
        base = dict(full=list(map(Fraction,range(24))),constant=[Fraction(2)]*24,
                    origin=0, pooled=0, blind=0, inner=0, lead=0, uniform=0)
        shifted = bench.effects(base,range(24))
        self.assertEqual(shifted["pairing"],Fraction(-23,2))
        self.assertEqual(shifted["pairing_at_prior"],shifted["pairing"])
        self.assertEqual(shifted["change_at_prior"],-2)


if __name__=="__main__":
    unittest.main()
