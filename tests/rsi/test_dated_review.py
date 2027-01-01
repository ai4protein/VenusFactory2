"""The one-target reviewer never takes a fifth outcome as input."""
from dataclasses import replace
import unittest

from agent.scientist.evidence_lab import audit_policy as p
from agent.scientist.evidence_lab import dated_review as d
from agent.scientist.evidence_lab import forecast_review as q


def rule(install="1", restore="-1", update="100e"):
    return p.Rule.parse(dict(rank="100a", probe="100u", install=install, restore=restore,
                             update=update, select="100jj"))


def item(prob):
    return q.Case(500, prob, 450, 550, (0,)*8)


def example(y=(0,1,1,0)):
    return d.Trial(tuple((item(200+j*100),v) for j,v in enumerate(y)), item(900))


def common():
    series = [(600,)*5, (100,)*5, (300,)*5, (200,)*5, (400,)*5]
    keys = [(0,1,None),(1,2,0),(1,3,0),(1,4,0)]
    output = []
    for t,options in enumerate(keys,1):
        rows = tuple(None if k is None else q.Track(series[k][:t],(series[k][t],)) for k in options)
        menu = q.Menu(rows,(0,)*t)
        output.append((options,menu,menu.empirical()))
    return tuple(output)


class Dated(unittest.TestCase):
    def test_shape(self):
        task = example()
        self.assertEqual(task.outcomes,(0,1,1,0))
        self.assertEqual(len(task.predict(rule())),5)
        self.assertRaises(ValueError,replace,task,observations=task.observations+((task.target,0),))
        self.assertRaises(ValueError,example,(True,0,0,1))
        self.assertRaises(ValueError,replace,task,target=(task.target,1))

    def test_authority(self):
        yes, back = rule(), rule("-1","1")
        chain = (yes,back,yes,None,None)
        blank = d.succession(example(),chain)
        self.assertEqual([v.actor for v in blank],[0,1,0,0])
        self.assertEqual([v.version for v in blank],[1,0,0,0])
        chain = (yes,back,yes,yes,None)
        steps = d.succession(example(),chain)
        self.assertEqual([v.actor for v in steps],[0,1,0,3])
        self.assertEqual([v.version for v in steps],[1,0,3,3])
        self.assertEqual([v.choice for v in steps],[1,2,1,0])
        locked = d.succession(example(),chain,authority="frozen")
        self.assertEqual([v.actor for v in locked],[0]*4)
        self.assertEqual([v.version for v in locked],[1,2,3,3])
        self.assertTrue(all(x.actor is None for x in d.succession(example(),chain,authority="empirical")))

    def test_return_empty_slot(self):
        versions = rule(), None, None, rule("2","3"), None
        out = d.succession(example(),versions)
        self.assertEqual(out[-1].positions,(3,None,0))
        self.assertEqual(out[-1].version,0)
        self.assertEqual(len(out[-1].predictions),1)
        self.assertRaises(ValueError,out[-1].grade,(0,1))
        self.assertRaises(ValueError,d.succession,example(),versions[:-1])
        self.assertRaises(ValueError,d.succession,example(),versions,authority="oracle")

    def test_unchosen_feedback(self):
        decision = rule("-1","-1","100e")
        observations = d.advise(decision,common())
        self.assertEqual([x.choice for x in observations],[0]*4)
        self.assertEqual(observations[1].positions,(1,2,0))
        self.assertEqual(observations[1].memory,(1000,0))
        muted = d.advise(decision,common(),forget=True)
        self.assertTrue(all(x.memory == (0,0) for x in muted))
        self.assertEqual(observations[-1].predictions,(100,))
        changed = d.advise(rule("1","2"),common())
        self.assertEqual([x.choice for x in changed],[1,2,2,2])
        self.assertEqual([x.menu for x in changed],[x.menu for x in observations])

    def test_inconsistent_offer(self):
        rows = common()
        a,b,c = rows[1]
        menu = replace(b, tracks=(replace(b.tracks[0],past=(100,200)),*b.tracks[1:]))
        self.assertRaises(ValueError,d.advise,rule(),(rows[0],(a,menu,menu.empirical()),*rows[2:]))
        for bad in [((1,1,0),b,c), ((1,2,4),b,c), (a,b,2), (a,b,False)]:
            self.assertRaises(ValueError,d.advise,rule(),(rows[0],bad,*rows[2:]))

    def test_temporal_prefix(self):
        chain = (rule("1g","1s"),rule(),None,rule(),rule())
        base = example()
        first = d.succession(base,chain)
        for t in range(4):
            labels = list(base.outcomes)
            labels[t] = 1-labels[t]
            other = example(labels)
            self.assertEqual(base.predict(rule())[:t+1],other.predict(rule())[:t+1])
            self.assertEqual(first[:t],d.succession(other,chain)[:t])
        new = replace(base,target=item(100))
        self.assertEqual(first[:3],d.succession(new,chain)[:3])

    def test_only_incumbent(self):
        initial = rule("1","1")
        options = (initial,None,None,None,None)
        path = d.succession(example(),options,authority="forget",adapt=False)
        self.assertTrue(all(item.actor == item.version == 0 and item.memory == (0,0) for item in path))
        self.assertEqual(path[-1].predictions,(900,))


if __name__ == "__main__":
    unittest.main()
