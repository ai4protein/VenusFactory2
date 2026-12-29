"""No-network tests of the public population audit."""
import unittest

from check_frame import check_events, check_tree, check_screen
from identity import key


def receipts(status='ok'):
    common = dict(query=key('test'),attempt=1)
    a = dict(common,utc='2026-12-01T03:04:01.000+00:00',event='start')
    b = dict(common,utc='2026-12-01T03:04:01.005+00:00',event=status)
    b.update(dict(size=10,digest=key('page')) if status=='ok' else dict(status=503))
    return [a,b]


class ReceiptTest(unittest.TestCase):
    def test_public_pairing_and_retry(self):
        a,b = receipts('failed')
        x,y = receipts()
        for r in [x,y]:
            r['utc']=r['utc'].replace('01.00','02.00')
            r['attempt']=2
        self.assertEqual(len(check_events([a,b,x,y])[key('test')]),2)
        for bad in ([a,b,x], [x,y], [a,b,a,b], [a,dict(b,status=403)], [a,b,x,dict(y,size=0)],
                    [a,b,dict(x,utc=a['utc']),y], [a,b,x,dict(y,query=key('other'))]):
            with self.assertRaises(ValueError):
                check_events(bad)

    def test_annual_accounting(self):
        with self.assertRaises(ValueError):
            check_tree({2020:12},[],{})

    def test_screening_inconsistency(self):
        data = dict(by_year={'2018':{'eligible':4},'2017':{'eligible':2}},
                    steps={'eligible':6})
        with self.assertRaises(ValueError):
            check_screen(data,{2017:4,2018:4})


if __name__ == '__main__':
    unittest.main()
