"""Synthetic trajectories exercised on the common development groups, without calls."""
from fractions import Fraction as Q
import json
import unittest

import operator_readout as rd
import operator_pilot as op
import operator_rules as core
from test_operator import answers
import validate_operator


class Readout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def send(prompts):
            choices = answers(prompts,["g3-s0-reassigned"])
            for k,r in choices.items():
                if r["program"] is None:
                    continue
                if "-s2-" in k:
                    r["program"] = dict(update=["mul",0.1,"mean"],entry="u",keep=0)
                    r["formula_digest"] = op.digest(op.wire(r["program"]))
            return choices
        cls.runlog = op.run(send)
        cls.out = rd.transfer(cls.runlog)

    def test_replay(self):
        proof = validate_operator.validate(self.runlog)
        self.assertEqual(proof["slots"],39)
        self.assertEqual(proof["rows"],45)

    def test_controls_match(self):
        scheduled = json.loads(op.f.read(op.HERE/"refits.json"))
        for model in core.MODELS:
            archive = scheduled["models"][model]["groups"][40:]
            for name,field in (("main","main"),("weak","light"),("strong","strong"),
                               ("unchanged","unchanged")):
                key = self.out["controls"][name]
                values = self.out["values"][key]["full"][model]
                for g,raw in zip(values["groups"],archive,strict=True):
                    rows = raw["arms"][field]["decisions"]
                    self.assertEqual(Q(g[1]),rd.mean(Q(r["c"]) for r in rows))
                    self.assertEqual(Q(g[2]),rd.mean(Q(r["gain"]) for r in rows))
                    self.assertEqual(Q(g[4]),rd.mean(Q(r["best"]) for r in rows))
                    self.assertEqual(Q(g[0]),rd.mean(Q(r["proposed"][2]) for r in rows))

    def test_shifts(self):
        frozen = json.loads(op.f.read(op.HERE/"refits.json"))
        key = self.out["controls"]["main"]
        for model in core.MODELS:
            for shift in ("self","next","previous"):
                rows = self.out["values"][key][shift][model]["groups"]
                for scored,raw in zip(rows,frozen["models"][model]["groups"][40:],strict=True):
                    cases = raw["arms"]["source_"+shift]["decisions"]
                    self.assertEqual(Q(scored[2]),rd.mean(Q(r["gain"]) for r in cases))
            empty = self.out["values"][key]["empty"][model]["values"]
            self.assertEqual(Q(empty["gain"]),0)
            self.assertEqual(Q(empty["audit"]),0)

    def test_paths(self):
        self.assertEqual(len(self.out["paths"]),9)
        self.assertEqual(len(self.out["opportunities"]["records"]),39)
        self.assertEqual(self.out["opportunities"]["actions"]["F"],1)
        for k,v in self.out["paths"].items():
            if k=="0-reassigned":
                self.assertEqual(v["submitted"][3],v["installed"][2])
            for mode in rd.MODES:
                self.assertEqual(len(v[mode]),6)
        for p in op.SEQS:
            x = self.out["crosses"][str(p)]
            self.assertEqual(len(x),16)
            for g in rd.EPOCHS:
                self.assertEqual(x[f"{g}-{g}"],self.out["paths"][f"{p}-linked"]["installed"][g])

    def test_stopped(self):
        with self.assertRaises(ValueError):
            rd.transfer(dict(self.runlog,stopped=True))
