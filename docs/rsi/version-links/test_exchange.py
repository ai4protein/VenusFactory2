"""A changed second-stage expression can affect later entry evidence."""
from fractions import Fraction as Q
import unittest

from exchange import square
import test_transfer


class Exchange(unittest.TestCase):
    def test_equal_and_nonidentical(self):
        ep = test_transfer.make_episodes()
        paths = test_transfer.make_histories()
        for path in paths.values():
            for i in (0,2):
                path[i]["installed"] = {"entry":0,"keep":0}
            path[4]["installed"] = {"entry":["add","under",1],"keep":-4}
        identical = square(ep,paths,1,3)
        self.assertEqual(set(identical["distinct_actions"].values()),{0})
        self.assertEqual(identical["entry"]["mean"],"0")
        result = square(ep,paths,3,5)
        means = {k:Q(x["mean"]) for k,x in result["means"].items()}
        self.assertEqual(Q(result["entry"]["mean"])+Q(result["keep"]["mean"]),
                         means["55"]-means["33"])
        self.assertEqual(2*Q(result["entry"]["mean"]),
                         means["53"]-means["33"]+means["55"]-means["35"])
        self.assertGreater(result["distinct_actions"]["55"],0)
