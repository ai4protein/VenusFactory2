"""Projection integrity and split-preserving deletion."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import exposure
from tally import wire,digest


class Prior(TestCase):
    def test_split(self):
        before = [1,2,3,4,5]
        target = [6,7,8,9,10]
        mask = {1,2,4,5,6,10}
        self.assertEqual(exposure.remove(before,mask),[3])
        self.assertEqual(exposure.remove(target,mask),[7,8,9])
        self.assertEqual(len(before),5)

    def test_committed_visible(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            obj = dict(number=6,year=2012,seeds=[12,18])
            raw = wire([obj])
            path = folder/"x.json"
            path.write_bytes(raw)
            r = dict(count=1,status=200,request="x",shown=digest(raw),year=2012)
            fetch = lambda log:list(exposure.projections(folder,dict(attempts=log),"shown"))
            self.assertEqual(fetch([r]),[(6,(2012,obj))])
            for rows in ([r,r],[dict(r,count=2)],[dict(r,status=403)]):
                with self.assertRaises(ValueError):
                    fetch(rows)
            path.write_bytes(raw+b" ")
            with self.assertRaises(ValueError):
                fetch([r])
