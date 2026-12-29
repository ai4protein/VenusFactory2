import json
from datetime import date
from pathlib import Path
import tempfile
import unittest

import identity as source
import transport


class TestFrame(unittest.TestCase):
    def test_project(self):
        sample = dict(source='MED', id='9001', title='New  study!', pmcid='pmc123',
                      doi='HTTPS://doi.org/10.000/Test', pubType='journal article; Review',
                      journalTitle='New journal', journalIssn='1471-2105; 1932-6203',
                      firstPublicationDate='2024-02-29')
        dates = date(2024,2,1), date(2024,2,29)
        item = source.project(sample, *dates)
        self.assertEqual(item['t'], source.key('new study'))
        self.assertTrue(item['review'])
        self.assertEqual(item['serials'], ['14712105','19326203'])
        self.assertEqual(item['d'], source.key('10.000/test'))
        self.assertNotIn('New', json.dumps(item))
        with self.assertRaises(ValueError):
            source.project(dict(sample, pmid='8'), *dates)
        with self.assertRaises(ValueError):
            source.project(dict(sample, firstPublicationDate='2024-03-01'), *dates)

    def test_serials(self):
        self.assertEqual(source.serials('1471-2105; 14712105;'), ['14712105'])
        self.assertEqual(source.serials('1471-2105; 14712104'), [])
        self.assertEqual(source.serials('  '), [])
        self.assertEqual(source.serials('2434-561X'), ['2434561X'])

    def test_days(self):
        a,b,c = date(2024,2,28),date(2024,2,29),date(2024,3,1)
        self.assertEqual(source.dates(a,c),[(a,b),(c,c)])
        with self.assertRaises(ValueError):
            source.dates(b,b)

    def test_quota(self):
        with tempfile.TemporaryDirectory() as dd:
            path = Path(dd)/'events'
            q = source.key(source.API+'search?x')
            transport.append(path,dict(event='start',attempt=1,query=q))
            client = transport.Client(path)
            self.assertEqual(transport.lines(path)[-1]['event'],'interrupted')
            transport.append(path,dict(event='start',attempt=2,query=q))
            transport.append(path,dict(event='failed',attempt=2,query=q,status=429))
            with self.assertRaises(ValueError):
                transport.Client(path).get('search?any')
            with self.assertRaises(ValueError):
                client.get('unrelated')

    def test_scope(self):
        self.assertEqual(sum(source.inventory().values()), 100197)
        data = transport.pack(dict(request=dict(queryString='a'),hitCount=1,resultList={}))
        with self.assertRaises(ValueError):
            source.parse(data,'b',None,None)
        with self.assertRaises(ValueError):
            source.parse(data,'a',None,None)


if __name__ == '__main__':
    unittest.main()
