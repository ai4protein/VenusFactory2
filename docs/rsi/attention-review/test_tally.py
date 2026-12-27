from copy import deepcopy
import unittest

import orientation as o
import tally as t
import verify_counts


class Checks(unittest.TestCase):
    def test_replay(self):
        verify_counts.check()

    def test_dates(self):
        self.assertEqual(len(t.NAMES)*(len(t.YEARS)+1), 51)
        for date in ((), (2002,), (2022,), (2005, 2006)):
            with self.assertRaises(ValueError):
                t.expression("kinase", date)
        with self.assertRaises(ValueError):
            t.expression("other", t.YEARS)

    def test_wrong_fields(self):
        rendered = t.translation("receptor", (2012,))
        item = dict(status=200, warnings={}, total=10, translation=rendered)
        self.assertEqual(t.audit(item, "receptor", (2012,)), 10)
        for text in (rendered.replace("[Title]","[All Fields]"), rendered+" OR x",
                     rendered.replace("2012","2013")):
            with self.assertRaises(ValueError):
                t.audit(dict(item,translation=text), "receptor", (2012,))

    def test_orientation(self):
        row = dict(citedByPmids=[2,3], citedByPmidCount=2,
                   citedByPmidsByYear=[{"3":2010},{"2":2010}])
        self.assertEqual(o.links(row), {2:2010,3:2010})
        for item in ({"2010":[3]}, {"3":False}, {"3":0}, {"3":9999}, {"2":2010},
                     {"4":2010}, {"03":2010}, {"3":2010,"4":2010}):
            altered = deepcopy(row)
            altered["citedByPmidsByYear"][0] = item
            with self.assertRaises(ValueError):
                o.links(altered)

    def test_zero_and_missing(self):
        self.assertEqual(o.links(dict(citedByPmids=[], citedByPmidCount=0, citedByPmidsByYear=[])), {})
        with self.assertRaises(ValueError):
            o.links(dict(citedByPmids=None, citedByPmidCount=0, citedByPmidsByYear=[]))


if __name__ == "__main__":
    unittest.main()
