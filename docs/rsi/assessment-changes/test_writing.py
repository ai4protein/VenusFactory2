"""Verify schedule balance, counterfactual feedback and oracle agreement on synthetic inputs."""
from collections import Counter
from copy import deepcopy
import json
from random import Random
import unittest

import editions as e
import compose
import feedback as f
import edition_oracle as alt
import schedule as s
from test_access_oracle import draft
from test_admission import fixture


class Writing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.info,cls.pools = compose.prepare(5,fixture())
        cls.same = compose.prepare(2,fixture())[1]["wave1"]

    def test_order(self):
        jobs = []
        for g,total in enumerate((12,36,36,48,48),1):
            groups = s.groups(g)
            ids = [case for batch in groups for case in batch]
            self.assertEqual(len(ids),total)
            jobs.extend(ids)
            for column in zip(*groups,strict=True):
                self.assertEqual(Counter(x.split("-")[2] for x in column),{k:4 for k in s.arms(g)})
            if g in (2,3):
                self.assertTrue(all(len({n.split("-")[1] for n in batch}) == 1 for batch in groups))
            if g > 3:
                for block in range(12):
                    pair = {s.label(block,arm,g) for arm in ("paired","swapped")}
                    self.assertEqual(sum(pair <= set(names) for names in groups),1)
        self.assertEqual(len(jobs),len(set(jobs)))
        self.assertEqual(len(jobs),180)

    def test_fork(self):
        for b in range(12):
            self.assertEqual(s.predecessors(b,"paired",4),s.predecessors(b,"swapped",4))
            normal = s.predecessors(b,"paired",5)
            other = s.predecessors(b,"swapped",5)
            self.assertEqual(normal[:3],other[:3])
            self.assertNotEqual(normal[3],other[3])
            self.assertEqual(s.predecessors(b,"withheld",3)[1],s.label(b,"withheld",2))
        for a in s.ORDER:
            names = [s.role(s.parent(a,g),g) for g in range(2,6)]
            self.assertEqual(names,["wave1","wave2","wave4","wave3"] if a=="swapped" else list(e.WAVES))

    def test_displacement(self):
        for g,n in enumerate((40,41,40,39),2):
            first = tuple(range(n))
            for b in range(12):
                mapped = f.permute(b,g,first)
                self.assertEqual(sorted(mapped),list(first))
                self.assertFalse(any(i == j for i,j in zip(mapped,first,strict=True)))

    def test_absent_proposal(self):
        edits = (f.REFERENCE,None)
        self.assertEqual(f.offer(edits,teaching=False),(f.REFERENCE,None,None,None,None))
        self.assertEqual(f.offer(edits,teaching=True),(f.REFERENCE,None,None,f.REFERENCE,None))
        self.assertRaises(ValueError,f.offer,(),teaching=False)
        self.assertRaises(ValueError,f.offer,(None,)*5,teaching=True)

    def test_known_histories(self):
        rng = Random(1922)
        for g in (4,5):
            for i,episode in enumerate(self.pools["wave4"][0][:7]):
                subj = f.task(episode)
                x,y = alt.view(episode.cases),episode.known
                for _ in range(5):
                    events = (draft(rng),)*(g-2)+(None,draft(rng))
                    models = f.offer(events,teaching=False)
                    other = [model.export() if model else None for model in models]
                    for authority in ("active","frozen","empirical","forget"):
                        for active in (True,False):
                            actual = f.d.succession(subj,models,authority=authority,adapt=active)
                            series = [alt.predict(x,y,r)[int(active)] if r else None for r in other]
                            check = alt.v.journey(y,series,other,authority=authority)
                            self.assertEqual(e.pack([step.export() for step in actual]),e.pack(alt.v.entries(check)))
                    common = f.d.advise(events[-1],episode.path,forget=True)
                    check = alt.v.journey(y,[list(seq) for seq in episode.values],[other[-1]],
                                          rotation=i%4,authority="forget")
                    self.assertEqual(e.pack([step.export() for step in common]),e.pack(alt.v.entries(check)))

    def test_feedback(self):
        rng = Random(991)
        edit = draft(rng)
        traces,reports = set(),[]
        for arm in s.arms(2):
            text,meta,report = f.make("test",self.info,self.same,4,arm,(edit,),[])
            p = [edit.export()]
            traces.add(meta["path"])
            s.validate(text,"test",meta,2,arm,p)
            result = alt.verify(text,meta,"test",self.info,4,arm,p,[],self.same)
            self.assertEqual(report,result)
            reports.append(report)
        self.assertEqual(len(traces),1)
        self.assertEqual(reports[0]["positives"],reports[1]["positives"])
        self.assertNotEqual(reports[0]["losses"],reports[1]["losses"])
        self.assertIsNone(reports[2])

    def test_change_terminal_label(self):
        episodes,truth = self.same
        meta = []
        for labels in (truth,tuple(1-y for y in truth)):
            _,record,_ = f.make("test",self.info,(episodes,labels),2,"paired",(f.REFERENCE,),[])
            meta.append(record)
        self.assertEqual(meta[0]["path"],meta[1]["path"])
        self.assertNotEqual(meta[0]["report"],meta[1]["report"])

    def test_grammar(self):
        updates = [f.REFERENCE.export()]
        text,details,_ = f.make("opening",self.info,self.same,0,"paired",(f.REFERENCE,),[])
        body = json.loads(text.split("\n",1)[1])
        for fault in range(6):
            data = deepcopy(body)
            meta = deepcopy(details)
            if fault == 0:
                data["fit"]["initial"][0][1] += 1
            elif fault == 1:
                data["history"].append({})
            elif fault == 2:
                data["report"]["examples"][0][3][-1] = True
            elif fault == 3:
                data["report"]["common"]["counts"][3] = 0
            elif fault == 4:
                data["report"]["note"] = "unexpected free text"
            elif fault == 5:
                data["fit"]["document"] = 0
            meta.update(history=e.sha(e.pack(data["history"])),report=e.sha(e.pack(data["report"])))
            value = "opening\n"+e.pack(data).decode()
            with self.subTest(fault=fault):
                self.assertRaises(ValueError,s.validate,value,"opening",meta,2,"paired",updates)
