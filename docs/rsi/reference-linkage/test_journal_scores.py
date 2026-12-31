import unittest

import journal_scores as t
from test_method_order import offers,questions

np=t.np


def endpoints(seed=888):
    results=questions(seed,4)
    return [{"held":row["held"][:i]} for i,row in enumerate(results,1)]


class JournalMeans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.drafts=offers()
        cls.ref=t.d.Reference(questions(95,2))
        cls.bank=t.d.Support(questions(111,2,7))
        cls.z=t.m.runs(0,cls.drafts,cls.ref,cls.bank)
        cls.held=t.Held(endpoints(),cls.bank.n)

    def test_scale(self):
        for ranker in self.ref.fixed:
            result=self.held.values(ranker)
            self.assertEqual(result.shape,(8,))
            self.assertTrue(np.array_equal(result[:4],result[4:]))
            for j,row in enumerate(endpoints()):
                extended={"held":row["held"]*(12//len(row["held"]))}
                want=t.d.Endpoint([extended]).values(ranker)
                self.assertEqual(result[j],int(want[0]))

    def test_size(self):
        rows=endpoints()
        with self.assertRaises(ValueError):
            t.Held(rows,1)
        for n in (0,5):
            sample=endpoints()
            sample[0]["held"]*=n
            with self.assertRaises(ValueError):
                t.Held(sample,3)

    def test_ties(self):
        z=endpoints()
        for row in z:
            for v in row["held"]:
                v[0]=11
                v[1]=[[0]*12]*12
        result=t.Held(z,3).values(self.ref.fixed[0])
        self.assertTrue((result==27720).all())

    def test_counter(self):
        sample=np.zeros((3,1,14),dtype=np.int16)
        sample[:,:,5:8]=[[[1,2,3]],[[2,0,1]],[[2,2,2]]]
        sample[:,0,8]=[0,2,1]
        scores=np.array([[[3,7,5]],[[7,-1,6]],[[9,9,9]]],dtype=np.int64)
        out=t.classified(scores,sample,False)
        for k in ("keep_missed","restore_harmed","optimal_ties","keep_tied","offer_tied","previous_tied",
                  "tied_winner_chosen","keep_best_alone","offer_best_alone"):
            self.assertEqual(out[k],1,k)
        self.assertEqual(out["loss_total"],5)
        self.assertEqual(out["below"],2)

    def test_recount(self):
        x,offsets,z,stats,rows=t.evaluate(self.drafts,0,self.ref,self.held,self.z,True)
        self.assertEqual(len(rows),30)
        self.assertEqual(z.shape,(34,2,4))
        values={k:np.tile(v,(12,1)) for k,v in x.items()}
        for q in t.m.contrasts.design():
            want=sum(w*values[a,k,g] for w,a,k,g in q.terms)
            index=[v.name for v in t.m.contrasts.design()].index(q.name)
            self.assertTrue(np.array_equal(want[0],z[index].ravel()))
        for offset in offsets:
            one={k:np.tile(v,(12,1)) for k,v in offset.items()}
            target=t.m.contrasts.paired(one)
            self.assertTrue(np.array_equal(target[:,0],t.contrast(offset)))
        self.assertEqual(stats["withheld",5,"decision"]["invalid"],2)
        self.assertEqual(stats["withheld",5,"journal"]["invalid"],8)
        for (arm,g,kind),raw in stats.items():
            self.assertEqual(raw["decisions"],2 if kind=="decision" else 8)
        self.assertTrue(all(r[-1]==4*t.FULL and r[-3]>=0 and r[-2]>=1 for r in rows))
