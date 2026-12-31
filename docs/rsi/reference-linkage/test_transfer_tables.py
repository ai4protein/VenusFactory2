import csv
from fractions import Fraction as F
import io
import json
import unittest

import transfer_tables as t
from test_method_order import questions,offers
from test_journal_scores import endpoints


def trial():
    result,position,choices,counts,mask={},[],[],[],{}
    ref=t.s.d.Reference(questions(157,2))
    props=offers()
    for idx,g in enumerate(t.GROUPS):
        h,j=idx+2,4-idx
        held=t.s.Held(endpoints(50+idx)[:j],h)
        bank=t.s.d.Support(questions(240+idx,h,7))
        z=t.s.m.runs(0,props,ref,bank)
        _,series,effects,stats,decisions=t.s.evaluate(props,0,ref,held,z)
        mask[g]=dict(journal=[1]+[0]*(j-1))
        result[g]=t.np.stack([effects]*12,axis=1)
        for b in t.BLOCKS:
            for k,values in enumerate(series):
                t.means(position,values,t.s.UNIT*h*j,b,k,g)
            choices.extend((g,b,*row) for row in decisions)
            counts.extend(t.error_rows(stats,g,b,j))
    return result,position,choices,counts,mask


def rows(blob):
    return list(csv.DictReader(io.StringIO(blob.decode("utf-8"))))


class Tables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args=trial()
        cls.payload=t.summarize(*cls.args)

    def test_files(self):
        self.assertEqual(len(self.payload),7)
        numbers={"by_position":2592,"controller":900,"errors":720,"steps":1512,"sensitivity":102}
        for name,n in numbers.items():
            data=rows(self.payload[name+".csv"])
            self.assertEqual(len(data),n,name)
            self.assertNotIn(None,data[0])
        paired=json.loads(self.payload["paired.json"])
        self.assertEqual(len(paired["keys"]),34)
        for g,v in paired["values"].items():
            self.assertTrue(t.np.array_equal(v,self.args[0][g]))
        report=json.loads(self.payload["estimates.json"])
        self.assertEqual(report["draws"],50000)
        self.assertEqual(len(report["contrasts"]),34)

    def test_step_differences(self):
        data=rows(self.payload["steps.csv"])
        values={tuple(v[k] for k in t.STEP[:5]):F(int(v["value_num"]),int(v["value_den"])) for v in data}
        for v in data:
            g=int(v["generation"])
            if g==0:
                self.assertEqual(v["delta_num"],"")
            else:
                key=tuple(v[k] for k in t.STEP[:4])
                expected=values[(*key,str(g))]-values[(*key,str(g-1))]
                self.assertEqual(F(int(v["delta_num"]),int(v["delta_den"])),expected)

    def test_sensitivity(self):
        data=rows(self.payload["sensitivity.csv"])
        keys=[x.name for x in t.s.m.contrasts.design()]
        for q in data:
            k=keys.index(q["contrast"])
            parts=[]
            for g in t.GROUPS:
                a=self.args[0][g][k,:,:,1:]
                parts.append(F(int(a.sum()),a.size*t.stats.SCALE))
            value=sum(parts)/2 if q["scope"]=="pooled" else parts[t.GROUPS.index(q["scope"])]
            self.assertEqual(value,F(int(q["restricted_num"]),int(q["restricted_den"])))

    def test_reject(self):
        arrays,p,decisions,counts,flags=self.args
        with self.assertRaises(ValueError):
            t.steps(p[:-1]+[p[0]])
        sizes={g:z.shape[2:] for g,z in arrays.items()}
        bad=[(*decisions[0][:-1],1)]+decisions[1:]
        with self.assertRaises(ValueError):
            t.check_decisions(bad,counts,sizes)
        with self.assertRaises(ValueError):
            t.check_decisions(decisions,counts[:-1],sizes)
        with self.assertRaises(ValueError):
            t.sensitivity(arrays,{g:dict(journal=[1,1,1,1]) for g in t.GROUPS})
