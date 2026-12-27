from copy import deepcopy
from unittest import TestCase
from random import Random

import inventory
from access import pack, sha
import acquire
import allocation
import pilot
import sample


class Inputs(TestCase):
    @classmethod
    def setUpClass(cls):
        rng = Random(143)
        pool = {}
        for i in range(580):
            journal = str(i), "paper"+str(i)
            pool[journal] = [(f"{y}-01-{d:02d}", str(y*1000000+i*50+d),
                              ("sig"+str(i),"z"+str(i)+"-"+str(d)), rng.randrange(2))
                             for y in (1998,*sample.YEARS) for d in range(1,13)]
        first,stages,trace = allocation.allocate(pool,sample.YEARS,pilot.YEARS)
        groups = list(range(len(first)))
        cls.fit = dict(groups=groups,rows=first,results=pilot.support(first,groups),lock=pilot.pin())
        cls.panels = acquire.panels(stages)
        data = [dict(period=[y,m,m+2],reported=10000,returned=10000)
                for y in (*pilot.YEARS,*sample.YEARS) for m in (1,4,7,10)]
        cls.flow = dict(panels=cls.panels,sample_gate=True,search=data,repeated=deepcopy(data[:12]),
                        allocation=trace,protocol=sample.pin(),
                        population=dict(outlets=len(pool),unambiguous=len(pool),records=dict(kept=400000)),
                        pilot=sha(pack(cls.fit)),pilot_gate=cls.fit["results"]["advance"])
        if cls.flow["pilot_gate"]:
            cls.flow["capacity"] = sample.capacity(stages,cls.panels)

    def test_inventory(self):
        self.assertEqual(sum(inventory.check_frame(self.flow).values()),400000)
        inventory.check_fit(self.flow,self.fit)
        self.assertEqual([p["score"] for p in self.panels],[24]*6+[120])

    def test_change_fails(self):
        for key in ("membership","support","blocked","roles"):
            flow = deepcopy(self.flow)
            if key=="membership":
                flow["search"][0]["returned"] -= 1
            if key=="support":
                flow["panels"][1]["support"] -= 1
            if key=="blocked":
                flow["allocation"]["stages"][0]["blocked"] += 1
            if key=="roles":
                flow["panels"][-1]["components"] -= 1
            with self.assertRaises(ValueError):
                inventory.check_frame(flow)

    def test_pilot_changed(self):
        changed = deepcopy(self.fit)
        changed["groups"][-1] = 0
        with self.assertRaises(ValueError):
            inventory.check_fit(self.flow,changed)
