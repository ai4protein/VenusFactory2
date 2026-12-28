"""No models or external requests."""
from datetime import date
from unittest import TestCase
from unittest.mock import patch

import acquire
import sample
import pilot
import study
from access import pack
from test_protocol import block


class Archive(TestCase):
    def test_calendar_and_protocol(self):
        self.assertEqual(pilot.YEARS,(1998,1999,2000))
        self.assertEqual(sample.YEARS,tuple(range(2001,2008)))
        self.assertEqual(study.run.TRAIN,sample.TRAIN)
        self.assertEqual(study.run.REVIEW,sample.REVIEW)
        self.assertIs(study.readout.sample,sample)
        self.assertIs(study.readout.pilot,pilot)
        self.assertNotIn("OPEN_ACCESS",acquire.QUERY)
        self.assertEqual(len(set((sample.pin(),pilot.pin(),study.methods()))),3)

    def test_unusable_date_cannot_move_quarters(self):
        rows = [acquire.intake.fields(dict(id=str(i),firstPublicationDate=day),2001)
                for i,day in enumerate(("2001-03-31","2001-04-01","2001-02-29","", "2000-12-31"))]
        altered,n = acquire.date_filter(rows,date(2001,1,1),date(2001,3,31))
        self.assertEqual(n,4)
        self.assertEqual([v[3] for v in altered],["2001-03-31","","","",""])
        self.assertEqual([v[0] for v in altered],[v[0] for v in rows])
        self.assertEqual(rows[1][3],"2001-04-01")

    def test_size_floor_and_support(self):
        stages = [block(y,24 if y!=2007 else 80) for y in sample.YEARS]
        checks = acquire.panels(stages)
        self.assertTrue(all(x["usable"] for x in checks))
        for v in ("groups","rows"):
            stages[-1][v].pop()
        bad = acquire.panels(stages)
        self.assertFalse(bad[-1]["usable"])
        self.assertFalse(sample.capacity(stages,bad)["advance"])
        stages[2]["calibration"].pop()
        self.assertFalse(acquire.panels(stages)[2]["usable"])
        stages[0]["groups"][3]=2
        with self.assertRaises(ValueError):
            acquire.panels(stages)

    def test_recover_short_page(self):
        def page(n,*keys):
            return pack(dict(hitCount=n,resultList=dict(result=[
                dict(id=str(k),source="MED",firstPublicationDate=f"2001-01-0{k}")
                for k in keys])))
        with patch("acquire.a.fetch",side_effect=[page(2,1),page(1,1),page(1,2)]), \
                patch("acquire.log"),patch("intake.log"):
            items,n=acquire.interval(2001,date(2001,1,1),date(2001,1,2),"abc")
        self.assertEqual((n,len(items)),(2,2))
        with patch("acquire.a.fetch",return_value=page(2,2)),patch("acquire.log"):
            with self.assertRaises(ValueError):
                acquire.interval(2001,date(2001,1,2),date(2001,1,2),"abc")
