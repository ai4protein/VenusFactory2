"""Offline checks of the archived numerical decision study."""
from pathlib import Path
import copy
import json
import unittest
from unittest.mock import patch

import numpy as np
import independent as exact
import probe
import verify

HERE=Path(__file__).resolve().parent


class Timing(unittest.TestCase):
    def setUp(self):
        self.panel=probe.cohort(2020)
        self.rows=self.panel[:,3].reshape(-1,6)

    def test_current_outcome_invisible(self):
        for mode in probe.VARIANTS:
            coefs=probe.fit(self.panel,4,0,mode)
            obs=self.rows.copy()
            trial,keep=probe.apply(obs,coefs,mode)
            obs[:,3:]=1234567
            a,b=probe.apply(obs,coefs,mode)
            np.testing.assert_array_equal(trial,a)
            np.testing.assert_array_equal(keep,b)
            obs[:,2]=-11111111
            np.testing.assert_array_equal(trial,probe.apply(obs,coefs,mode)[0])

    def test_fit_uses_only_permitted_paths_and_times(self):
        for mode in probe.VARIANTS:
            for g in (2,3,4):
                new=self.panel.copy()
                new[4]=0
                new[:,g-1:]=0
                for orig,revised in zip(probe.fit(self.panel,g,4,mode),probe.fit(new,g,4,mode),strict=True):
                    np.testing.assert_array_equal(orig,revised)

    def test_no_donor_reused_in_nested_fits(self):
        calls=[]
        assign=probe.assign

        def capture(x,paths,variant):
            calls.append(list(paths))
            return assign(x,paths,variant)

        for mode in probe.VARIANTS:
            with patch.object(probe,"assign",capture):
                calls.clear()
                probe.fit(self.panel,4,4,mode)
                self.assertEqual(len(calls),12)
                paths=calls[0]
                self.assertEqual(paths,[p for p in range(12) if p!=4])
                for i,p in enumerate(paths):
                    q=paths[(i+1)%11]
                    self.assertEqual(set(calls[i+1]),set(paths)-{p,q})

    def test_rotate_only_the_pair(self):
        ids=[0,4,7]
        obs=probe.assign(self.panel,ids,"rotate")
        test=self.panel[ids].reshape(3,-1,6)
        for j in range(3):
            np.testing.assert_array_equal(obs[j,:,2:4],test[(j+1)%3,:,2:4])
            for k in (0,1,4,5):
                np.testing.assert_array_equal(obs[j,:,k],test[j,:,k])

    def test_failed_offers_are_zero_payoff(self):
        for year in (2020,2021):
            raw=probe.cohort(year)
            fail=raw[...,5].astype(bool)
            self.assertEqual(fail[:,3].sum(),7*raw.shape[-2])
            self.assertFalse(raw[fail].any(axis=0)[:5].any())

    def test_zeros_and_rank(self):
        with self.assertRaises(ValueError):
            probe.regress(np.zeros((10,2)),np.arange(10))
        with self.assertRaises(ArithmeticError):
            exact.solve([(1,0,0)]*5)
        a,b=probe.apply(self.rows,(np.zeros(3),np.zeros(4)),"learn")
        self.assertFalse(a.any() or b.any())
        self.assertFalse(exact.yes((0,2,1),1,-2,100))

    def test_hypothetical_decisions(self):
        self.assertEqual(exact.decide("gate",None,0,0,3,None)[0],"R")
        self.assertEqual(exact.decide("gate",None,0,1,-1,None)[0],"W")
        self.assertEqual(exact.decide("gate",None,0,1,0,None)[0],"A")

    def test_exact_checker_catches_changed_action(self):
        original=json.loads((HERE/"result.json").read_bytes())["2021"]
        truth=exact.main()["2021"]
        verify.compare(original,truth)
        bad=copy.deepcopy(original)
        bad["results"]["learn4"]["actions"]="X"+bad["results"]["learn4"]["actions"][1:]
        with self.assertRaises(ValueError):
            verify.compare(bad,truth)

    def test_matched_withdrawal(self):
        data={(0,0,0):("A",0,10,0),(1,0,0):("W",0,-4,0),
              (2,0,0):("R",0,50,0),(3,0,1):("A",0,-20,0)}
        scores=exact.effects(data,list(data))
        self.assertAlmostEqual(scores["matched"]*4*exact.PER_OFFER,7)

    def test_rotation_is_not_feedback_from_an_extra_document(self):
        raw=probe.assign(self.panel,probe.P,"rotate").reshape(-1,6)
        natural=self.panel.reshape(-1,6)
        self.assertEqual(sorted(map(tuple,raw[:,2:4])),sorted(map(tuple,natural[:,2:4])))


if __name__=="__main__":
    unittest.main()
