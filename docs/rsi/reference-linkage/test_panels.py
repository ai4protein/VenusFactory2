from copy import deepcopy
import random
import unittest

import coding
import local_covariates
import panel_check as second
import panels as first
from test_reading import review,sample


def inputs(stage):
    source={}
    schedule={}
    next_id=0
    for g in first.p.GROUPS:
        data=dict(histories=[],held=[])
        for k in range(3):
            def take(n,role="support"):
                nonlocal next_id
                i=next_id
                next_id+=1
                if role==stage:
                    links=[[j+3,j*2] for j in range(10)]
                    source[i]=(dict(slot=i,group=g,titles=list(range(22)),contexts=list(range(8))),links)
                return [i,n]
            data["held"].append(take(4-k,"endpoint"))
            data["histories"].append(dict(audit=[take(5),take(2)],delay=[take(5)]))
        schedule[g]=data
    return schedule,source


def fake(stage):
    def q(n):
        return [[10,[[0]*12 for _ in range(12)]] for i in range(n)]
    return {g:[dict(held=q(3)) if stage=="endpoint" else dict(audit=q(7),delay=q(5))
               for _ in range(3)] for g in first.p.GROUPS}


class Questions(unittest.TestCase):
    def test_permutations(self):
        for stage in ("support","endpoint"):
            schedule,source=inputs(stage)
            for i in range(16):
                seed=bytes([i])*32
                a=first.select(schedule,stage,seed,source)
                b=second.replay(schedule,stage,seed,source)
                self.assertEqual(a,b)
                for entries in a.values():
                    for row in entries:
                        seen={}
                        for role in row.values():
                            for slot,idx,options,label in role:
                                self.assertEqual(len(set(options)),12)
                                self.assertEqual(options[label],source[slot][1][idx][1])
                                self.assertEqual(seen.setdefault(slot,set(options)),set(options))
            self.assertNotEqual(a,first.select(schedule,stage,bytes(32),source))

    def test_invalid_slot(self):
        schedule,source=inputs("support")
        g=first.p.GROUPS[0]
        hist=schedule[g]["histories"][0]
        hist["delay"]=hist["audit"][:1]
        for f in (first.select,second.replay):
            with self.assertRaises(ValueError):
                f(schedule,"support",bytes(32),source)

    def test_membership(self):
        for idx in range(4):
            schedule,source=inputs("support")
            row,links=next(iter(source.values()))
            if idx==0:
                row["titles"].pop(0)
            elif idx==1:
                row["contexts"].append(-1)
            elif idx==2:
                row["slot"]+=1
            else:
                row["group"]="unknown"
            with self.assertRaises(ValueError):
                first.select(schedule,"support",bytes(32),source)

    def test_sizes(self):
        for stage,other,total,key in (("support","endpoint",72,"audit"),("endpoint","support",18,"held")):
            value=fake(stage)
            self.assertEqual(first.check(value,stage),total)
            with self.assertRaises(ValueError):
                first.check(value,other)
            for n in range(6):
                z=deepcopy(value)
                item=z["classes"][0][key][0]
                if n==0:
                    item[0]=True
                elif n==1:
                    item[1][2][0]=1
                elif n==2:
                    item[1][3][2]=True
                elif n==3:
                    item[1].pop()
                elif n==4:
                    item.append("extra")
                else:
                    z["classes"][0]["raw"]=[]
                with self.assertRaises(ValueError):
                    first.check(z,stage)

    def test_reference_coordinates(self):
        prng=random.Random(232355)
        words=["atlas","oil","orange","books","book","glasses","blue","stories","story",
               "bronze","river","cane","axes","glass","post","lamp","street","wing","rotor"]
        for n in (12,31,35):
            raw=coding.reading.read_article(review(n),sample())
            for _ in range(8):
                raw["citing"]=prng.choices(words,k=6)
                for entry in raw["references"]:
                    entry["words"]=prng.choices(words,k=prng.randint(3,60))
                for a in raw["anchors"]:
                    a.update(pre=prng.choices(words,k=prng.randint(6,26)),
                             post=prng.choices(words,k=prng.randint(0,12)))
                _,symbols=coding.project(raw)
                for i in range(8):
                    panel=prng.sample(range(n),12)
                    library=coding.fields.Library([raw["references"][k]["words"] for k in panel],raw["citing"])
                    item=raw["anchors"][i]
                    v=library.score(item["pre"],item["post"])
                    self.assertEqual(v,second.independent(symbols,panel,i))
                    self.assertEqual(v,local_covariates.score(symbols,panel,i))

    def test_zero_columns(self):
        _,doc=coding.summary(review(16),sample())
        doc["contexts"][0]=[[len(doc["groups"])]*6,[]]
        doc["groups"].append([999,[999]])
        panel=list(range(12))
        self.assertEqual(local_covariates.score(doc,panel,0),second.independent(doc,panel,0))
