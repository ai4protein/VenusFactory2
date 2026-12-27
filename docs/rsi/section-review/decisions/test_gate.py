from itertools import product
import unittest
import gate as g


def case(x):
    return [[1,1,500000000000],[1+x,0,500000000000+x*200000000000]]


def journal(signs):
    return [[case(x) for x in signs] for _ in range(3)]


class Gates(unittest.TestCase):
    def test_signs(self):
        for u,v,w in product((-1,0,1),repeat=3):
            windows=journal((u,v,w))[0]
            for start in (0,1):
                d=1-2*start
                for label,rule in g.BASELINES.items():
                    (a,b,c),actions=g.decisions(rule,windows,start)
                    install={"never":False,"always":True,"latest":d*u>0,"proxy":d*u<0,"cumulative":d*u>0}[label]
                    back={"never":False,"always":False,"latest":d*v<0,"proxy":d*v>0,"cumulative":d*(u+v)<0}[label]
                    self.assertEqual(a,start^install)
                    self.assertEqual(b,start^(install and not back))
                    self.assertEqual(c,start^(not back))
                    self.assertEqual(actions[1][0] is not None,install)
    def test_tie(self):
        self.assertEqual(set(g.indicators([case(0)],0)),set(g.SYMBOLS))
        self.assertEqual(g.indicators([case(-1)],1)["e"],-1)
        self.assertTrue(all(g.decisions(g.BASELINES["latest"],[case(0)]*3,i)[0]==(i,i,1-i) for i in (0,1)))
    def test_nonanticipation(self):
        for u,v in product((1,0,-1),repeat=2):
            for rule in g.BASELINES.values():
                a=g.decisions(rule,[case(u),case(v),case(1)],0)
                b=g.decisions(rule,[case(u),case(v),case(-1)],0)
                self.assertEqual(a,b)
                c=g.decisions(rule,[case(u),case(-v),case(1)],0)
                self.assertEqual(a[0][0],c[0][0])
    def test_feedback(self):
        block=[journal(x) for x in product((0,1,-1),repeat=3)]
        for rule in g.BASELINES.values():
            linked=list(g.events(block,rule))
            control=list(g.events(block,rule,True))
            self.assertEqual(len(linked),27*3*2*3)
            self.assertEqual([x[:-2] for x in linked],[x[:-2] for x in control])
            for i,k,a,m,sel,act,why,value,delta in control:
                target=block[(i+13)%27][k][1 if m==0 else 2]
                self.assertEqual(value,target[sel][0])
                self.assertEqual(delta,target[sel][0]-target[1-sel][0])
            lengths=[len(g.prompt(rule,g.feedback(block,rule,flag))) for flag in (True,False)]
            self.assertEqual(lengths[0],lengths[1])
    def test_no_execution(self):
        for bad in ("+12cco;","-5poo","1+2","__import__","+00ooo  +00ooo","+02ooz","-20ooo\n"):
            with self.assertRaises(ValueError):g.parse(bad)
        self.assertEqual(len(g.parse("+01coo")),83)
