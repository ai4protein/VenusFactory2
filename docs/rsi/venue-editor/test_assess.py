"""No private directories, service requests or real model results."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import assess
import run_editor
from test_transfer import fixture
from trajectories import policies, source_rows


class FrozenReview(unittest.TestCase):
    def test_outcome_assignment_and_multiplicity(self):
        panel,book = fixture()
        seed = "dc"*32
        reference = {k:policies(source_rows(panel,k),panel["blocks"]) for k in ("adjusted","title")}
        record = assess.summaries(panel,panel,book,seed,panel,reference,"one",draws=60)
        # Each axis has ten core, four adjacent, nine lineage, four paired
        # submission and six conventional contrasts, plus 4 x 4 common votes.
        self.assertEqual(len(record["inference"]["contrasts"]),2*(10+4+9+4+6)+16)
        self.assertEqual(len(record["outer_inference"]["contrasts"]),16)
        self.assertEqual(record["inference"]["level"],.9875)
        self.assertEqual(record["outer_inference"]["journals"],10)
        self.assertEqual(record["outer_full_width"]["groups"],5)
        for m in ("policy/G5-G1","edit/G5-G3"):
            self.assertEqual(record["primary"]["effects"][m],record["descriptor"]["effects"][m])
        assess.compare(record,json.loads(json.dumps(record,allow_nan=False)))
        self.assertTrue(assess.transport_checks(book)["enough"])
        for p in (3,6):
            book["history"][f"{p}-masked"][2]["child"] = None
        self.assertFalse(assess.transport_checks(book)["enough"])

    def test_gate_before_private_projection(self):
        _,book = fixture()
        info = dict(feasibility=dict(enough=False),accounting=dict(physical=dict(all={})))
        with patch.object(assess,"audit",return_value=(info,book,{})), \
             patch.object(run_editor,"read",return_value=info), \
             patch("fit_venues.labels",side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError,"Inadequate delivery"):
                assess.project()
            info["feasibility"]["enough"] = True
            info["accounting"]["physical"]["all"]["reported_model_mismatch"] = 1
            with self.assertRaisesRegex(ValueError,"Inadequate delivery"):
                assess.project()

    def test_poor_support_stops_registration(self):
        report = dict(adequate=False,journals=300,blocks=300)
        files = {"verification.json":dict(fit=dict(verified=True),summary="x",development="x",
                                          coefficients=dict(verified=True,articles=7200),
                                          support=deepcopy(report)),
                 "inventory.json":dict(eligible=True,development=300,train=2500,receipts=dict(archive="x")),
                 "roster.json":dict(dev=dict(journals=300,n=7200,blocks=300),
                                    one=dict(journals=100),two=dict(journals=100),train=dict(n=2500))}
        with patch("check_support.verify",return_value=report), \
             patch.object(run_editor,"read",side_effect=lambda file:files.get(file.name,{})), \
             patch.object(run_editor,"digest",return_value="x"):
            with self.assertRaisesRegex(ValueError,"Failed support"):
                run_editor.prerequisites()
            report["adequate"] = True
            with self.assertRaisesRegex(ValueError,"Unbound"):
                run_editor.prerequisites()
            files["verification.json"]["support"] = report
            self.assertEqual(run_editor.prerequisites(),report)

    def test_venue_subsets_preserve_the_same_mean(self):
        import prior_venues
        import trajectories as t
        panel,book = fixture()
        flags = [True,False,False]*20
        totals = prior_venues.describe(panel,book,flags)
        self.assertEqual(totals["fresh"]["journals"],20)
        self.assertEqual(totals["fresh"]["blocks"]+totals["previous"]["blocks"],80)
        for g in t.ROUNDS:
            bank = t.programs(book,"real",g,"installed")
            gains = t.paired_gains(t.source_rows(panel,"adjusted"),bank)
            means = t.effects(gains,t.d.judge(bank,gains),panel["blocks"])
            for axis,x in means.items():
                avg = sum(v["means"][f"real/G{g}"][axis]*v["journals"] for v in totals.values())/60
                self.assertAlmostEqual(x.mean(),avg)
        with self.assertRaises(ValueError):
            prior_venues.describe(panel,book,flags[:-1])

    def test_compare_typed(self):
        for a,b in ((1.,1),(True,1),({"m":3},{"n":3}),([0.],[1e-5]),(0.,float("nan"))):
            with self.assertRaises(ValueError):
                assess.compare(a,b)


if __name__=="__main__":
    unittest.main()
