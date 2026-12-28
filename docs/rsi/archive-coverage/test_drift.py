"""Exclusivity and direction checks for post hoc loss accounting."""
from unittest import TestCase

from drift import category, summarize


class Changes(TestCase):
    def test_cases(self):
        refuse = (6,0,False,False,False)
        latent = (6,0,False,False,True)
        trial = (9,0,True,False,False)
        keep = (5,0,True,True,True)
        for x,y,k in ((trial,refuse,"declined"),(refuse,keep,"opened"),
                      (keep,trial,"restored"),(trial,keep,"retained"),
                      (refuse,latent,"unused_vote"),(trial,trial,"unchanged")):
            self.assertEqual(category(x,y),k)
        record = summarize([(2,keep,trial),(2,trial,keep),(1,refuse,latent)])
        self.assertEqual(record["n"]["distinct_journals_changed"],1)
        self.assertEqual(record["n"]["improved"],1)
        self.assertEqual(record["n"]["worsened"],1)
        self.assertEqual(record["effect"],0)
        self.assertLess(record["contributions"]["restored"],0)

    def test_illegal_change(self):
        with self.assertRaises(ValueError):
            summarize([(0,(6,0,False,False,True),(5,0,False,False,False))])
