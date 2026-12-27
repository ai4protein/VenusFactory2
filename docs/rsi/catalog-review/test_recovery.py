"""Synthetic retrieval cases, including a short final cursor page."""
from datetime import date
import json
from unittest import TestCase
from unittest.mock import patch

import sample as s


def row(k, day):
    return dict(source="MED",isOpenAccess="N",id=str(k),firstPublicationDate=day)


def page(n,*rows):
    return json.dumps(dict(hitCount=n,resultList=dict(result=rows))).encode()


class Repair(TestCase):
    def call(self, responses, stop=2):
        with patch("sample.a.fetch",side_effect=responses) as f,patch("sample.log"),patch("intake.log"):
            result = s.interval(2022,date(2022,1,1),date(2022,1,stop),"test")
            self.assertEqual(f.call_count,len(responses))
            return result

    def test_agreement(self):
        a,b = row(1,"2022-01-01"),row(2,"2022-01-02")
        out,n = self.call([page(2,a),page(1,a),page(1,b)])
        self.assertEqual([r[0][0] for r in out],["1","2"])
        self.assertEqual(n,2)
        self.assertEqual(self.call([page(2),page(0),page(2,b,dict(b,id="3"))])[1],2)

    def test_conflicts(self):
        a,b = row(1,"2022-01-01"),row(2,"2022-01-02")
        for failed in ([page(2,a),page(1,dict(a,title="different")),page(1,b)],
                       [page(2,a),page(1,a),page(0)],
                       [page(2,a),page(1,dict(a,id="7")),page(1,b)],
                       [page(2,a),page(1,a),page(1,dict(b,id="1"))],
                       [page(1,a,b)]):
            with self.assertRaises(ValueError):
                self.call(failed)
        with self.assertRaises(ValueError):
            self.call([page(2,a)],1)
