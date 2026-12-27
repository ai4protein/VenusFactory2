from dataclasses import replace
import unittest

import chronology as c


def empty():
    return ((),set(),set(),set(),set())


def fake(i,y=2012,j=None):
    return c.Identity(i, y, (c.digest(str(i).encode()),), ("D"+str(i),),
                      "A"+str(i), None, j or str(i), ("name"+str(i),))


class Chronology(unittest.TestCase):
    def test_calendar_never_leaks_back(self):
        first = {2009:[fake(1,2009)], 2012:[fake(2),fake(3)]}
        sets, details = c.run(empty(),first)
        later = replace(fake(4,2013),titles=fake(2).titles,linked=(3,))
        both, more = c.run(empty(),dict(list(first.items())+[(2013,[later])]))
        for year in first:
            self.assertEqual(sets[year],both[year])
            self.assertEqual(details["annual"][str(year)],more["annual"][str(year)])
        self.assertEqual(both[2013],[])
        state = c.Screen(empty())
        state.step(2012,first[2012])
        with self.assertRaises(ValueError):
            state.step(2009,first[2009])

    def test_previous_aliases(self):
        item = fake(10)
        for pos in (1,2,3,4):
            hist = empty()
            hist[pos].add({1:bytes.fromhex(item.titles[0]),2:item.abstract,3:item.dois[0],
                           4:item.titles[0]}[pos])
            self.assertFalse(c.run(hist,{2012:[item]})[0][2012])

    def test_author_and_journal(self):
        x, y = fake(2), fake(1)
        y = replace(y,authors=x.authors)
        state = c.Screen(empty())
        picked, _ = state.step(2012,[x,y])
        self.assertEqual(len(picked),1)
        other = [fake(3,2014,picked[0].journal), replace(fake(4,2014),authors=x.authors)]
        self.assertEqual(state.step(2014,other)[0],[])
        common = replace(y,journal=x.journal)
        self.assertEqual(len(c.run(empty(),{2012:[x,common]})[0][2012]),2)

    def test_duplicate_across_roles(self):
        current = fake(1)
        rejected = replace(fake(2,2011),ineligible="unknown_links",dois=current.dois)
        later = replace(fake(3,2013),titles=current.titles)
        result,_ = c.run(empty(),{2011:[rejected],2012:[current],2013:[later]})
        self.assertFalse(any(result.values()))

    def test_all_copies_within_year(self):
        for k in ("abstract","titles","dois"):
            a, b = fake(1), fake(2)
            b = replace(b,**{k:getattr(a,k)})
            self.assertEqual(c.run(empty(),{2012:[a,b]})[0][2012],[])
        a = replace(fake(1),linked=(2,3))
        groups = {2012:[a,fake(2)],2014:[fake(3,2014)]}
        self.assertFalse(any(c.run(empty(),groups)[0].values()))

    def test_no_refill(self):
        items = [fake(1),fake(2)]
        selected,_ = c.run(empty(), {2012:items}, {"2012":[1]})
        self.assertEqual(selected[2012],items[:1])

    def test_second_provider_coverage(self):
        expected = {str(y):[] for y in c.DEVELOPMENT}
        expected["2012"] = [1,2]
        data = dict(review=True, version=False, title="t", abstract="a", dois=[],
                    links=[], authors=["n"], journal="j")
        observations = {str(i):(2012,dict(data,number=str(i))) for i in (1,2,3)}
        aliases = {i:dict(number=i,status="covered",year=2012,title="t") for i in (1,2)}
        for invalid in ({1:aliases[1]}, {**aliases,3:dict(number=3,status="absent")},
                        {**aliases,1:dict(aliases[1],year=2013)},
                        {"1":aliases[1],2:aliases[2]}):
            with self.assertRaises(ValueError):
                c.make_identities({},observations,invalid,original=expected)
        absent = {1:aliases[1],2:dict(number=2,status="absent")}
        result = c.make_identities({},observations,absent,original=expected)
        self.assertEqual(result[2012][1].ineligible,"absent")
        with self.assertRaises(ValueError):
            c.make_identities({},observations,aliases)

    def test_conflicting_provider(self):
        r = dict(number="1", review=True, version=False, title="t", abstract="a", dois=["d"],
                 links=[], authors=["z"], journal="j")
        for title, doi, ok in (("t","w",False),("v","d",True),("t",None,True),("v",None,False)):
            alt = dict(number=1,title=title,doi=doi,status="covered")
            self.assertEqual(c.question(2012,r,alt).ineligible is None,ok)
        with self.assertRaises(ValueError):
            c.question(2012,r,dict(alt,number=9))


if __name__=="__main__":
    unittest.main()
