"""Mock-only acquisition and format checks. Never contact a remote service."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from xml.etree import ElementTree as ET

import access_xml as a
from format_pilot import project, select
from test_markup import example
from transport import append,lines,stamp


class Receipts(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'log.jsonl'
        self.root,source=example()
        self.records={0:source}
        self.raw=ET.tostring(self.root)
        self.patch=patch('access_xml.SPACE',.005)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def run_one(self,fetch):
        client=a.Reader(self.path,self.records,project,fetch)
        return client.run([0])

    def test_attempts_resume(self):
        r=self.run_one(lambda _:self.raw)[0]
        self.assertEqual(r['contexts'],14)
        self.assertEqual(self.run_one(lambda _:self.fail('repeated')),[r])
        receipts=lines(self.path)
        self.assertEqual(a.inspect(receipts)[0],{0:r})
        for rows in [receipts[:-1],receipts*2,[receipts[0],dict(r,request='0'*64)]]:
            with self.assertRaises(ValueError):
                a.inspect(rows)

    def test_expired_record(self):
        def gone(ident):
            raise HTTPError('unused',404,'offline mock',{},None)
        self.assertEqual(self.run_one(gone)[0]['status'],404)
        self.assertEqual(len(lines(self.path)),2)

    def test_global_stop(self):
        def halt(ident):
            raise HTTPError('unused',429,'offline mock',{},None)
        with self.assertRaisesRegex(ValueError,'service halt'):
            self.run_one(halt)
        with self.assertRaisesRegex(ValueError,'previous access halt'):
            self.run_one(halt)
        self.assertTrue(a.inspect(lines(self.path),partial=True)[3])
        self.assertEqual(len(lines(self.path)),2)

    def test_recovered_opening_is_counted(self):
        binding=a.job_key(self.records[0])
        append(self.path,dict(utc=stamp(),slot=0,event='start',request=binding,attempt=1))
        r=self.run_one(lambda _:self.raw)[0]
        self.assertEqual(r['attempt'],2)
        self.assertEqual([v['event'] for v in lines(self.path)],['start','interrupted','start','complete'])
        self.assertEqual(a.inspect(lines(self.path))[0],{0:r})

    def test_oversize(self):
        self.assertEqual(self.run_one(lambda _:b'x'*(a.LIMIT+1))[0]['reason'],'oversize')

    def test_journals_stay_separate(self):
        roster=[dict(cluster=str(g),date=str(y)+'-02-01',i=str(g*100000+y*10+i))
                for y in (2019,2023) for g in range(74) for i in range(5)]
        plan=select(roster)
        self.assertEqual(set(plan),set(range(64)))
        self.assertEqual(len({v['cluster'] for v in plan.values()}),64)
        self.assertEqual(plan,select(roster[::-1]))


if __name__=='__main__':
    unittest.main()
