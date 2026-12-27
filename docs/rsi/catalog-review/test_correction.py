"""Shadow replay against brute force component removal. Only synthetic data."""
from dataclasses import replace
from unittest import TestCase

import campaign
import correction as c
import procedure as p
import sample
from test_protocol import block, schedule


class Shadow(TestCase):
    def test_omission_matches_fresh_replay(self):
        parent = p.Series(p.NEVER)
        approvals = []
        for j in range(3):
            train = p.panel(block(sample.TRAIN[j],4))
            raw = block(sample.REVIEW[j],5)
            raw["groups"] = [0,1,1,3,4]
            offer = (p.ALWAYS,p.CUMULATIVE,p.LATEST)[j]
            approval = c.Ballots(raw)
            approvals.append(approval)
            pending = parent.submit(offer,train)
            for drop in (None,0,1,3,4):
                reduced = replace(approval.panel,targets=tuple(
                    x for x,k in zip(approval.panel.targets,raw["groups"],strict=True) if k!=drop))
                correct = pending.resolve(reduced).active
                self.assertEqual(c.installed(parent,offer,approvals,drop),correct)
            parent = pending.resolve(approval.panel)

    def test_prediction_precedes_audit(self):
        rows = [
            (c.Case("one","reject",c.Q(1,4),c.Q(1,2)),p.NEVER,p.ALWAYS),
            (c.Case("two","revert",c.Q(-1,4),c.Q(0)),p.ALWAYS,p.NEVER)]
        def future(hit):
            data = block(3,4)
            data["rows"] = [[3,1,hit,hit] for _ in range(4)]
            return data
        _,good = c.close(c.History(),None,2,rows,lambda:future(3))
        _,bad = c.close(c.History(),None,2,rows,lambda:future(0))
        self.assertEqual(good["digest"],bad["digest"])
        self.assertNotEqual(good["gains"],bad["gains"])
        self.assertEqual(good["methods"]["full"]["helpful"],1)
        self.assertEqual(bad["methods"]["full"]["harmful"],1)

    def test_empty_wave(self):
        _,out = c.close(c.History(),None,1,[],lambda:block(2,2))
        self.assertEqual(out["n"],0)
        self.assertIsNone(out["methods"]["full"]["gain"])

    def test_failed_offers(self):
        series,blocks,ledger,*_ = schedule(True)
        blocks.append(block(sample.TEST,5))
        results = c.analyse(blocks.__getitem__,campaign.projection(series),ledger)
        for arm in p.ARMS:
            self.assertEqual(len(results[arm]),3)
            for r in results[arm]:
                self.assertGreaterEqual(r["excluded"]["unavailable"],1)
                self.assertEqual(r["n"]+sum(r["excluded"].values()),3)
            self.assertIn("after_one",results[arm][-1]["methods"])
