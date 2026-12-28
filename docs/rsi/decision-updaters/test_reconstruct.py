"""Exercise local child reconstruction without any real source records."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from intake import save
from recover import reconstruct


class ProjectionTest(unittest.TestCase):
    def test_cache_order_and_parent_digest(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            pins = [save(folder/f"sub-3-{i}.json",dict(total=1,rows=[i])) for i in (1,2)]
            digest = save(folder/"parent.json",dict(total=2,rows=[1,2]))
            record = dict(page=3,parts=pins,digest=digest,total=2)
            reconstruct(record,folder)
            for change in (dict(parts=pins[::-1]),dict(digest=pins[0]),dict(total=1)):
                with self.assertRaises(ValueError):
                    reconstruct(record|change,folder)
