"""Test alias propagation, duplicate handling and historical exclusions without records."""
from collections import defaultdict
import unittest

from identity import key
from screen import components, identifier_class, prior, screen


def item(n, **changes):
    i = n
    return dict(i=str(i), c='PMC'+str(i), d=key('d'+str(i)), t=key('t'+str(i)),
                ascii=key('a'+str(i)), venue=key('v'+str(i)), serials=[str(i)],
                date='2019-11-11', review=False) | changes


class Exclusions(unittest.TestCase):
    def test_alias_chain_uses_ineligible_bridges(self):
        r = [item(1), item(2, serials=['1','2'], date=''), item(3,venue=key('v2')),
             item(4, serials=['3']), item(5), item(6,serials=[],venue=None)]
        a = components(r)
        self.assertEqual(a,components(r[::-1])[::-1])
        self.assertEqual(len(set(a[:4])),1)
        self.assertNotEqual(a[4],a[0])
        self.assertIsNone(a[5])
        pool, flow = screen(r,defaultdict(set))
        self.assertEqual(len(pool),4)
        self.assertEqual(flow['volume']['journals_at_least']['3'],1)
        self.assertEqual(flow['steps']['incomplete'],2)

    def test_no_first_owner_privilege(self):
        for field in ('i','c','d','t','ascii'):
            row = item(1)
            r = [row, item(2,**{field:row[field]}),item(3)]
            pool, flow = screen(r,defaultdict(set))
            self.assertEqual(flow['steps']['duplicate'],2)
            self.assertEqual([v['i'] for v in pool],['3'])
            other, audit = screen(r[::-1],defaultdict(set))
            self.assertNotEqual(flow.pop('population'),audit.pop('population'))
            self.assertEqual((pool,flow),(other,audit))

    def test_cross_year_duplicate(self):
        row = item(1,date='2025-01-01')
        data = [row,item(2,d=row['d']),item(3,date='2017-12-31'),item(4,date='2024-02-29')]
        pool, flow = screen(data,defaultdict(set))
        self.assertEqual(flow['steps'],{'duplicate':2,'period':1,'eligible':1})
        self.assertEqual(len(pool),1)

    def test_preprint_namespace_is_separate(self):
        self.assertEqual(identifier_class('PPR123456'),'ppr')
        self.assertEqual(identifier_class('123456'),'med')
        for malformed in ('PPR', 'PPR 123', '00', 'PM123', 'A', ''):
            with self.assertRaises(ValueError):
                identifier_class(malformed)
        history = defaultdict(set, numbers={'PPR123456'})
        self.assertEqual(prior(item(123456),history),[])

    def test_history_signatures(self):
        r = item(555)
        for column, value in [('numbers','555'),('probes',key('555')),('titles',r['t']),
                              ('dois',r['d']),('extra_med',key('555')),('extra_pmc',key('pmc555')),
                              ('extra_ascii',r['ascii']),('extra_dois',r['d'])]:
            history = defaultdict(set)
            history[column].add(value)
            self.assertEqual(prior(r,history),[column])
            self.assertEqual(screen([r],history)[0],[])

    def test_conflicting_reasons_count_once(self):
        history = defaultdict(set, numbers={'1','2'},titles={item(1)['t']})
        data = [item(1),item(2,c=''),item(3)]
        pool, flow = screen(data,history)
        self.assertEqual(flow['steps'], dict(incomplete=1,prior=1,eligible=1))
        self.assertEqual(flow['overlaps'], dict(numbers=2,titles=1))
        self.assertEqual([r['i'] for r in pool],['3'])


if __name__ == '__main__':
    unittest.main()
