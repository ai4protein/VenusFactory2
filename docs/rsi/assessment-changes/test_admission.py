"""Synthetic checks that do not require XML archives, dates or article identifiers."""
from dataclasses import replace
from datetime import date, timedelta
import unittest
from unittest.mock import patch

import editions as e
import admission as a
import allocation
import independent
import intake as data
import reference as f
from test_eligibility import sample


def point(k, z=0):
    x = 400*k-1000
    return data.Point(k, (x, x*x//1000, 0, 0, 0, z, 0, 0))


def fixture():
    groups, rows, days = {}, [], {}
    start = date(2024, 1, 1)
    for name,size in zip(e.QUEUE,e.SIZES,strict=True):
        ids = sorted(range(len(rows), len(rows)+size), key=allocation.opaque)
        groups[name] = ids
        for j in ids:
            x = point(j%5, j*4%1000)
            days[j] = (start+timedelta(days=j), start+timedelta(days=91+j//2))
            rows.append([j, x.position, list(x.values), int((j*3)%7 < 2)])
    return days,groups,rows


class Metadata(unittest.TestCase):
    days = date(2024,3,1), date(2024,4,1)

    def test_initial(self):
        p = data.summarize(*sample(), self.days)
        self.assertEqual(p, data.Point(2,(-200,40,-667,0,-800,-987,1000,0)))
        self.assertEqual(p, data.summarize(*sample(terms=(" SOLID ",)), self.days))

    def test_topic_and_roles(self):
        raw,doc = sample(heading="One_x", description="Some <italic>Proteins</italic>")
        changed = raw.replace(b"</article>",b'<sub-article article-type="author-comment"/></article>')
        p = data.summarize(changed,doc,self.days)
        self.assertEqual(p.values[3:7],(1000,-867,-987,0))
        self.assertEqual(data.summarize(raw,doc,self.days).values[3],0)

    def test_rating(self):
        x = data.summarize(*sample(), self.days)
        for k,term in enumerate(data.LEVELS):
            second = data.summarize(*sample(v=2,terms=(term,)), self.days)
            self.assertEqual(k,second)
            self.assertEqual(data.changed(x,second),int(k!=2))
        self.assertRaises(ValueError,data.changed,x,True)

    def test_reject(self):
        for change in (dict(heading="other"),dict(terms=("solid","incomplete")),
                       dict(publication="wrong"),dict(group=False), dict(reports=2),
                       dict(v=2, previous="2024-03-02"),dict(v=2,update="2024-05-01")):
            self.assertRaises(ValueError, data.summarize, *sample(**change), self.days)

    def test_rounding(self):
        self.assertEqual(e.averaged(-5,2),-3)
        self.assertEqual(e.averaged(5,2),3)
        self.assertRaises(ValueError, replace, point(1), position=2)
        self.assertRaises(ValueError, replace, point(1), values=(0,)*8)


class Decision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dates, cls.roles, cls.rows = fixture()
        cls.x, cls.y = a.parse(cls.rows,cls.roles)
        cls.model = a.development_model(cls.roles,cls.x,cls.y)
        cls.bank = cls.roles["library"]
        cls.past = {i:cls.y[i] for i in cls.bank}
        cls.i = cls.roles["wave1"][0]

    def test_digest(self):
        self.assertEqual(a.support({1:4,2:2,3:1}),
                         dict(used=3,reads=7,largest=4,twice_or_more=2,sum_squared=21))

    def test_support(self):
        i = self.i
        ref = independent.independent_selection(i,self.dates,self.bank,self.x,False)
        obs = f.library_keys(i,self.dates,self.bank[::-1],self.x,forward=False)
        self.assertEqual(ref,obs)
        self.assertEqual(len({self.dates[j][1] for j in obs}),4)
        self.assertTrue(all(self.x[j].position == self.x[i].position for j in obs))

    def test_future(self):
        days = sorted({self.dates[j][1] for j in self.bank})
        d = self.dates.copy()
        for n in (3,4):
            d[self.i] = days[n], days[-1]+timedelta(days=100)
            args = self.i,d,self.bank,self.x
            if n == 3:
                self.assertRaises(ValueError,f.library_keys,*args,forward=True)
            else:
                keys = f.library_keys(*args,forward=True)
                self.assertEqual([d[j][1] for j in keys],days[:4])
                self.assertEqual(keys,independent.independent_selection(*args,True))

    def test_target_value_never_supplied(self):
        args = self.i,0,self.dates,self.bank,self.x
        self.assertRaises(ValueError,f.make,*args,self.y,self.model,forward=False)
        for bad in (self.i,self.bank[0]):
            self.assertRaises(ValueError,f.make,*args,{**self.past,bad:False},self.model,forward=False)

    def test_never_load_unapproved(self):
        d, roles, _ = fixture()
        roles.update(pending=[280], test=[281], unavailable=[282])
        for j in range(280,283):
            d[j] = date(2025,1,1),date(2026,1,1)
        with patch("allocation.verify_allocation"):
            self.assertEqual(len(data.development_keys(d,roles)),280)
            roles["wave4"][0] = 280
            self.assertRaises(ValueError,data.development_keys,d,roles)

    def test_replay(self):
        self.assertEqual(self.model.rates[-1],self.model.pooled)
        for i in range(4):
            args = self.i,i,self.dates,self.bank,self.x,self.past,self.model
            ep = f.make(*args,forward=False)
            self.assertEqual(len(ep.values),5)
            self.assertEqual(ep.path[0][0],(0,i+1,None))
            for turn,(_, menu, _) in enumerate(ep.path,1):
                self.assertTrue(all(t is None or len(t.new)==1 and len(t.past)==turn for t in menu.tracks))
            independent.exercise(*args,ep,forward=False)
            for y in (0,1):
                self.assertEqual(f.opportunities(ep,y),independent.consequences(*ep.comparison(),y))

    def test_no_backward_update(self):
        ep = f.make(self.i,1,self.dates,self.bank,self.x,self.past,self.model,forward=False)
        for j in range(4):
            altered = tuple(v if k!=j else 1-v for k,v in enumerate(ep.known))
            tracks = f.tracks(ep.cases,altered)
            self.assertTrue(all(x[:j+1] == y[:j+1] for x,y in zip(ep.values,tracks)))
            self.assertNotEqual(tracks[3][-1],ep.values[3][-1])

    def test_decision_boundaries(self):
        # 35^2 - 15^2 is exactly 1,000 millionths.
        for t in [(15,35,None),(35,15,16),(34,15,35),(500,500,500)]:
            for j,x in enumerate(t):
                if x is None:
                    continue
                fake = unittest.mock.Mock()
                fake.comparison.return_value = t,j
                for y in (0,1):
                    self.assertEqual(f.opportunities(fake,y),independent.consequences(t,j,y))
        self.assertEqual(independent.consequences((35,15,None),0,0)["keep_mistake"],1)
        self.assertEqual(independent.consequences((34,15,None),0,0)["keep_mistake"],0)

    def test_gate(self):
        capacity = {v:dict(total=12, waves=3) for v in a.CATEGORIES}
        good = {"fitting":True,**dict.fromkeys(e.WAVES,True)}
        self.assertTrue(a.decide(good,capacity))
        for v in a.CATEGORIES:
            for n,k in ((11,4),(20,2)):
                self.assertFalse(a.decide(good,{**capacity,v:dict(total=n,waves=k)}))
        self.assertFalse(a.decide({**good,"wave3":False},capacity))
        self.assertFalse(a.decide(good,{}))

    def test_admission_aggregate(self):
        with patch("allocation.seal",return_value={}):
            report = a.assess(self.dates,self.roles,self.rows)
        self.assertEqual(report["conditions"]["library"]["reads"],640)
        self.assertTrue(all(report["class_support"].values()))
        self.assertEqual(report["future_outcomes"],0)
        for name in e.WAVES:
            events = report["conditions"]["teaching"][name]["events"]
            self.assertEqual(events["install_offered"],len(self.roles[name]))

    def test_fail_closed(self):
        with patch("allocation.seal",return_value={}):
            report = a.assess(self.dates,self.roles,[r[:3]+[1] for r in self.rows])
        self.assertFalse(report["eligible"])
        self.assertRaises(ValueError,a.parse,self.rows[::-1],self.roles)


if __name__ == "__main__":
    unittest.main()
