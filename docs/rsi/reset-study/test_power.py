"""Checks of the *scenario model*. These do not measure agent performance."""
from dataclasses import replace
import json
from unittest import TestCase

import numpy as np

import power_scenarios as sim


class ScenarioTest(TestCase):
    scales = np.array([[.07,.03],[.06,.02]])

    def test_analytic_covariance(self):
        # For failures disabled, the between-arm difference is an AR process
        # starting at zero. Its stationary variance equals one arm's variance
        # because both arms' innovations have correlation one half.
        s = replace(sim.SCENARIOS[0], failure=0.)
        offsets, slopes = sim.draws(s,self.scales,"covariance",30_000)
        np.testing.assert_array_equal(slopes,np.ones_like(slopes))
        r = s.persistence
        def variance(arm):
            return s.path_sd**2/s.paths+self.scales[arm]**2/s.cases
        early = np.stack([variance(0),variance(1)])*(1-r**4)
        late = np.stack([variance(0),variance(1)])*(1-r**8+(1-r**4)*(1-2*r*r))
        np.testing.assert_allclose(offsets.var(axis=0),np.stack([early,late]),rtol=.04)
        expected = early*(r*r-1)
        np.testing.assert_allclose((offsets[:,0]*offsets[:,1]).mean(axis=0),expected,rtol=.06)
        shared = s.path_sd**2/s.paths*(1-r**4)
        self.assertAlmostEqual((offsets[:,0,0,0]*offsets[:,0,1,0]).mean(),shared,delta=.00011)
        self.assertAlmostEqual((offsets[:,0,0,0]*offsets[:,0,0,1]).mean(),
                               .5*(shared+(1-r**4)*np.prod(self.scales[0])/s.cases),delta=.00009)

    def test_delivery(self):
        s = replace(sim.SCENARIOS[0], failure=1.)
        x,y = sim.draws(s,self.scales,"all-fail",50)
        self.assertEqual(np.count_nonzero(x)+np.count_nonzero(y),0)
        s = replace(s,failure=.25)
        x,y = sim.draws(s,self.scales,"carry",5000)
        # Expected effect at each generation after retaining failed draws.
        values = [0.]
        for step in range(1,5):
            values.append(.75*step/2 + .25*values[-1])
        self.assertTrue((y>=0).all())
        np.testing.assert_allclose(y.mean(axis=0),[values[2],values[4]-values[2]],atol=.005)

    def test_minimum_signal_including_impossible_contrasts(self):
        offset = np.arange(10.).reshape((10,1,1,1))
        thresholds = np.array([[[10.]]])
        slopes = np.ones((10,1))
        self.assertAlmostEqual(sim.break_even(offset,slopes,thresholds),8.)
        slopes[5:8,0]=0
        self.assertIsNone(sim.break_even(offset,slopes,thresholds))
        self.assertAlmostEqual(sim.break_even(offset,slopes,thresholds-6),2.)
        with self.assertRaises(ValueError):
            sim.break_even(offset,-slopes,thresholds)

    def test_strict_boundary(self):
        off = np.full((5,1,1,1),.75)
        slope = np.ones((5,1))
        effect = sim.break_even(off,slope,np.ones((1,1,1)))
        self.assertGreater(.75+effect,1.)
        self.assertLessEqual(.75+np.nextafter(effect,0.),1.)

    def test_reproduction(self):
        archival = json.loads((sim.HERE/"power_verified.json").read_bytes())
        report = sim.run()
        self.assertEqual(report["precision_sha256"],archival["precision_sha256"])
        self.assertEqual(report["reference_passes"],archival["reference_passes"])
        self.assertEqual(len(report["scenarios"]),6)
        for row, saved in zip(report["scenarios"],archival["scenarios"]):
            self.assertEqual(row["scenario"],saved["scenario"])
            self.assertEqual(row["null_any"]["events"],saved["null_any"]["events"])
            self.assertAlmostEqual(row["critical_value"],saved["critical_value"],places=11)
            self.assertAlmostEqual(row["joint_80"],saved["joint_80"],places=11)
            np.testing.assert_allclose(row["sd"],saved["sd"],rtol=1e-11)
            np.testing.assert_allclose(row["limits"],saved["limits"],rtol=1e-11)
            for metric in ("joint","late_D"):
                counts = [row["detection"][k][metric]["events"] for k in sorted(row["detection"])]
                self.assertEqual(counts,sorted(counts))
                self.assertEqual(counts,[saved["detection"][k][metric]["events"]
                                         for k in sorted(saved["detection"])])
