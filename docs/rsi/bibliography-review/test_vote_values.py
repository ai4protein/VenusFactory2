"""Synthetic tests with the model service disabled."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import audit_tables
import episodes
import vote_values as vv
import writing as w
from test_numeric_replay import build, Buffer, TEMPLATE, digest


class TestVoteValues(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(patch.multiple(w, PROMPT=Buffer(TEMPLATE.encode()),
            BASE=Buffer(b"synthetic"), TEXT=digest(TEMPLATE.encode()), PLAN=digest(b"synthetic")))
        cls.enterClassContext(patch.object(w.delivery, "invoke", side_effect=AssertionError("delivery")))
        cls.raw = build(5)
        cls.output = vv.tables(cls.raw)

    def test_request_keys_and_gains(self):
        requests = self.output["vote_assignments"]
        self.assertEqual(len(requests), 102)
        self.assertEqual(sum(r["arm"]=="shared" for r in requests), 6)
        self.assertEqual(len(self.output["vote_replay"]), sum(r["lower"] for r in requests)*5)
        for r in self.output["vote_summary"]:
            self.assertEqual(r["changed"], r["gained"]+r["harmed"]+r["tied"])
            self.assertTrue(r["eligible"]>=r["matches"]>=r["changed"])
            self.assertTrue(r["episodes"]>=r["trials"]>=r["installs"]>=r["kept"])
            self.assertAlmostEqual(r["per_hundred"], 100*r["gain"]/r["slots"])

    def test_reconciles_original_costs(self):
        keys = ("g", "arm", "line", "level", "episode")
        audited = {tuple(r[k] for k in keys): r for r in audit_tables.study(self.raw)["votes"]
                   if r["decision"] and r["policy"]=="actual"}
        counts = {}
        for vote in self.output["vote_values"]:
            key = tuple(vote[k] for k in keys)
            counts[key] = counts.get(key, 0) + vote["original_cost"]
            self.assertEqual(vote["stage_slots"], audited[key]["stage_slots"])
            self.assertEqual(vote["flip_gain"], vote["continuation"]*(1-2*vote["advance"]))
        self.assertEqual(counts, {key: sum(r[f] for f in episodes.LOSSES) for key,r in audited.items()})

    def test_reset_and_coverage(self):
        self.assertTrue(self.output["vote_replay"])
        for r in self.output["vote_replay"]:
            if r["episode"]==1:
                self.assertEqual([r[k] for k in ("matches","gain","changed_at")], [0,0,0])

    def test_no_episodes_on_empty_panels(self):
        out = vv.tables(build(5,empty=(3,)))
        self.assertFalse(any(r["g"]==3 for r in out["vote_summary"]))
        self.assertTrue(all(not r["scheduled"] for r in out["vote_assignments"] if r["g"]==3))

    def test_inconsistent_prefix(self):
        bad = deepcopy(self.raw)
        row = next(iter(bad[0]["evaluation"]["paths"].values()))[0]
        row["prefix"][0] += 1
        with self.assertRaises(ValueError):
            vv.tables(bad)

    def test_aggregation_pairs_before_omission(self):
        rows = [dict(g=2, year=2014, arm="test", line=k, episode=1, method=method,
                     gain=delta if method=="continuation" else delta-1,
                     original=2, original_return=0, stage_slots=10)
                for k, delta in enumerate((-3,4)) for method in vv.METHODS]
        logged, against, *_ = list(vv.contrasts(rows))
        self.assertEqual((logged["omit_low"],logged["omit_high"]),(-7.5, 10))
        self.assertEqual((against["omit_low"],against["omit_high"]),(2.5, 2.5))
        with self.assertRaises(ValueError):
            list(vv.contrasts(rows[:-1]))
        with self.assertRaises(ValueError):
            list(vv.contrasts(rows+[rows[-1]]))
        rows[-1]["stage_slots"] = 20
        with self.assertRaises(ValueError):
            list(vv.contrasts(rows))

    def test_sign_transitions(self):
        rows = [dict(g=1, year=2012, arm="shared", level="lower", stage=1, advance=0,
                     continuation=w, hindsight=v) for v,w in [(3,-1),(2,0),(3,0),(0,-3),(0,0)]]
        out, = vv.sign_changes(rows)
        self.assertEqual([out[k] for k in ("positive_to_negative", "positive_to_tie", "tie_to_negative",
                                           "old_mistakes", "one_vote_mistakes")], [1,2,1,3,0])

    def test_units_and_vote_validation(self):
        raw = dict(prefix=[episodes.PRICE,0,-episodes.PRICE,0], action=1, votes=[True,False,True],
                   costs=[0]*6,realized=0)
        case,rows = vv.reconstruct(raw, 50, 1)
        self.assertEqual(case.differences, (50,0,-50,0))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["flip_gain"], -50)
        for d in (dict(action=0), dict(realized=1), dict(costs=[episodes.PRICE]*6),
                  dict(votes=[1, False, True])):
            with self.assertRaises(ValueError):
                vv.reconstruct(raw|d, 50, 1)
