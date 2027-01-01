"""Fictitious future manuscripts and rejected attempts to use unavailable evidence."""
from copy import deepcopy
from datetime import timedelta
import json
from unittest import TestCase
from unittest.mock import Mock

import editions as e
import fictional as fake
import observation_set as inputs
import terminal_paths as main
import verify_terminal as peer


class Chronology(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dates,cls.roles,cls.raw,cls.episodes = fake.new_cases()
        cls.permit = inputs.Boundary.authorize(cls.dates,cls.roles)

    def test_initial_only(self):
        accesses = []
        def read(i, v):
            accesses.append((i,v))
            return fake.synthetic(i,v)
        record = inputs.project(self.permit,self.dates,self.roles,read)
        self.assertEqual(record,self.raw)
        self.assertEqual(accesses[:361],[(i,1) for i in self.roles["pending"]+self.roles["test"]])
        self.assertEqual(accesses[361:],[(i,2) for i,y in record["library"]])
        self.assertFalse({i for i,v in accesses if v==2}.intersection(self.roles["test"]))
        self.assertTrue(set(self.roles["unavailable"]).isdisjoint({i for i,v in accesses}))

    def test_fail_before_reader(self):
        called = Mock()
        i = self.roles["test"][0]
        never = self.roles["unavailable"][0]
        old = self.episodes[0].support[0]
        self.assertRaises(ValueError,self.permit.initial,never,called)
        for k,recipients in [(i,[i]),(never,[i]),(old,[]),(old,[never]),(old,[old])]:
            self.assertRaises(ValueError,self.permit.prior,k,recipients,self.dates,called)
        invalid = self.dates.copy()
        for delay in (0,1):
            invalid[old] = (self.dates[old][0],self.dates[i][0]+timedelta(days=delay))
            self.assertRaises(ValueError,self.permit.prior,old,[i],invalid,called)
        called.assert_not_called()

    def test_unavailable_outcomes(self):
        for kind in range(5):
            data = deepcopy(self.raw)
            if kind == 0:
                data["outcome"] = 0
            elif kind == 1:
                data["features"][1][0] = data["features"][0][0]
            elif kind == 2:
                data["library"][0][0] = self.roles["test"][0]
            elif kind == 3:
                data["library"][0][1] = True
            else:
                data["support"][0][1].reverse()
            with self.subTest(kind=kind):
                self.assertRaises(ValueError,inputs.decode,data,self.dates,self.roles)

    def test_dependency(self):
        months,omit,info = inputs.dependency(self.dates,self.roles,self.episodes)
        self.assertEqual(len(set(months)),22)
        self.assertEqual(info["dates"],165)
        self.assertEqual(info["support"]["reads"],920)
        self.assertEqual(info["excluded"],sum(omit))
        self.assertEqual(info["primary"],230)
        self.assertEqual(info["target_changes_opened"],0)
        self.assertEqual(sum(info["first_months"]),230)

    def test_two_calculations(self):
        rows = fake.rules()
        primary = main.histories(rows)
        self.assertEqual(primary,peer.registry(rows))
        for i in range(4):
            episodes = self.episodes[i]
            sample = {k:values for k,values in primary.items() if k.startswith("edition33-00-")}
            record = main.project(i,episodes,sample)
            peer.confirm(i,episodes,sample,record)
            for case,data in record["programs"].items():
                self.assertEqual(data["forecasts"]["V"],data["forecasts"]["F"])
                self.assertEqual("J35" in data["traces"],case.endswith("-paired-5"))
                self.assertEqual(data["traces"]["J"][-1][4],
                                 next(iter(record["programs"].values()))["traces"]["J"][-1][4])
                if case.endswith("-1"):
                    self.assertEqual(data["forecasts"]["D"],data["forecasts"]["E"])
                    self.assertEqual(data["forecasts"]["J"],data["forecasts"]["H"])

    def test_substitution(self):
        ep = self.episodes[2]
        name = "edition33-04-paired-5"
        active = {name:main.histories(fake.rules())[name]}
        original = main.project(2,ep,active)
        raw = json.loads(e.pack(original))
        peer.confirm(2,ep,active,raw)
        for error in range(5):
            entry = deepcopy(raw)
            record = entry["programs"][name]
            if error == 0:
                record["forecasts"]["J"] += 1
            elif error == 1:
                record["traces"]["M"][0][2][0] += 1
            elif error == 2:
                record["traces"]["E"][2][1] = 99
            elif error == 3:
                entry["fixed"]["local"] -= 1
            else:
                entry["index"] = 3
            with self.subTest(error=error):
                self.assertRaises(ValueError,peer.confirm,2,ep,active,entry)

    def test_all_missing(self):
        rows = fake.rules()
        for r in rows:
            r.update(rule=None,status="invalid_expression")
        byname = peer.registry(rows)
        subset = {k:v for k,v in byname.items() if k.startswith("edition33-03-")}
        record = main.project(0,self.episodes[0],subset)
        peer.confirm(0,self.episodes[0],subset,record)
        options = [d["forecasts"] for d in record["programs"].values()]
        self.assertTrue(all(r["E"] == r["D"] == options[0]["D"] for r in options))
