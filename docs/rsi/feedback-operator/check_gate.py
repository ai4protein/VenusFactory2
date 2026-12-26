"""Synthetic checks for the descriptive update comparison."""
from unittest import TestCase, main

from gate import decision, markdown, review, units


def event(status,a,b,c):
    return dict(action=status,savings=[a,b,c],error="timeout" if status=="failed" else None)


class Update(TestCase):
    def test_opposing_subgroups(self):
        row=decision(event("reject",0,-3,2),[1000,2000],[2000,0],[1000,2000])
        self.assertAlmostEqual(row["crossed_gap"],-1000/32000)
        self.assertAlmostEqual(row["terminal_gap"],1000/32000)
        self.assertEqual(row["dev_gap"],0)
        self.assertTrue(row["wrong"])
        self.assertFalse(row["agreed_halves"])

    def test_withdrawal(self):
        row=decision(event("rollback",3,-4,-7),[0,0],[2000,2000],[0,0])
        self.assertFalse(row["wrong"])
        self.assertAlmostEqual(row["dev_gap"],4/(400*2304))
        self.assertAlmostEqual(row["exposure_gap"],2000/32000)
        self.assertEqual(row["terminal_gap"],0)
        self.assertEqual(row["crossed_gap"],0)

    def test_no_exposure(self):
        row=decision(event("failed",0,0,0),[9000,0],[0,0],[9000,0])
        self.assertEqual(row["delta"],0)
        self.assertTrue(row["sign_tie"])
        with self.assertRaises(ValueError):
            decision(event("accept",3,0,-7),[0,0],[2000,2000],[0,0])
        with self.assertRaises(ValueError):
            units([0,1/3])

    def test_chain(self):
        histories={}
        actual={}
        offers={}
        for path in map(str,range(1,13)):
            updates=[{},event("accept",1,0,0),event("rollback",5,-5,1),
                     event("reject",0,1,2),event("accept",2,-1,-4)]
            histories[path]=[dict(r,slot=f"g{g}-p{path}") for g,r in enumerate(updates,1)]
            actual[path]=[[x]*3 for x in [3.,4.,3.,3.,3.,5.]]
            offers[path]=[[x]*3 for x in [3.,4.,3.,2.,1.,5.]]
        rows=review({"histories":histories},{"aligned":actual,"install":offers})
        self.assertEqual(len(rows),48)
        self.assertEqual(sum(r["chosen"] for r in rows),-12)
        self.assertEqual(sum(r["wrong"] for r in rows),36)
        self.assertIn("Terminal errors",markdown(rows))


if __name__=="__main__":
    main()
