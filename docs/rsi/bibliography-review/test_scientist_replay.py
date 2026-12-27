"""Exercise the Scientist API from anonymous counts including unoffered cases."""
from unittest import TestCase
from unittest.mock import patch

import scientist_replay as api
from test_numeric_replay import build, Buffer, TEMPLATE, digest
import writing as w


class Scientist(TestCase):
    def setUp(self):
        self.enterContext(patch.multiple(w,PROMPT=Buffer(TEMPLATE.encode()),
                                         BASE=Buffer(b"synthetic"), TEXT=digest(TEMPLATE.encode()),
                                         PLAN=digest(b"synthetic")))
        self.enterContext(patch.object(w.delivery,"invoke",side_effect=AssertionError("delivery")))
        self.records = [x["evaluation"] for x in build(5,empty=(3,))]

    def test_full_sequence(self):
        response = api.verify(self.records)
        self.assertEqual(len(response),5)
        self.assertEqual(response[2],None)
        for arm in w.ARMS:
            self.assertEqual(response[0][arm],response[0]["linked"])
            for i in (1,2,3):
                self.assertEqual(response[0][arm][i],28)
        self.assertEqual(len(response[4]["linked"]),6)

    def test_nobody_offers_a_new_method(self):
        for scenario in ("missing","duplicate"):
            with self.subTest(scenario=scenario):
                for rows in self.records[0]["decisions"].values():
                    for row in rows:
                        row.update(program=None if scenario=="missing" else api.l.START,
                                   installed=row["parent"],upper=None,status=scenario)
                self.assertEqual(api.verify(self.records[:1]),[{arm:[28]*6 for arm in w.ARMS}])

    def test_mismatched_windows_and_incomplete_rows(self):
        r = self.records[0]
        path = next(iter(r["paths"].values()))
        path.extend(path)
        with self.assertRaisesRegex(ValueError,"unpaired stage budget"):
            api.verify(self.records)
        self.records[2]["decisions"]["concealed"].pop()
        del path[len(path)//2:]
        with self.assertRaisesRegex(ValueError,"line coverage"):
            api.verify(self.records)

    def test_missing_offer_claimed_for_an_actual_vote(self):
        row = next(r for r in self.records[0]["decisions"]["linked"] if r["upper"] is not None)
        row["status"] = "missing"
        with self.assertRaisesRegex(ValueError,"offer status"):
            api.verify(self.records)

    def test_changed_result(self):
        first = next(x for x in self.records[0]["decisions"]["linked"] if x["upper"] is not None)
        first["upper"]["realized"] += 1
        with self.assertRaisesRegex(ValueError,"independent decision"):
            api.verify(self.records)

    def test_assignment(self):
        row = self.records[1]["decisions"]["fresh"][1]
        row["parent"] = "0"*64
        with self.assertRaisesRegex(ValueError,"input parent"):
            api.verify(self.records)

    def test_mixed_slot_counts(self):
        self.records[0]["blocks"][1]["questions"] += 1
        with self.assertRaisesRegex(ValueError,"mixed widths"):
            api.verify(self.records)

    def test_realized_reading_count(self):
        path = [dict(base=[1,1,1,1],own=[5,2,3,4],action=j) for j in range(4)]
        self.assertEqual(api.counts(path),[4,5,7,10])
