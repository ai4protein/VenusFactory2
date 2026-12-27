"""Synthetic restart checks. No query leaves this process."""
from datetime import date
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase,mock
from urllib.error import HTTPError

import background
import identity_fetch
import review_index


class Recovery(TestCase):
    def test_metadata_bad_requests(self):
        for module,ids in ((background,[7]),(identity_fetch,["7"])):
            with self.subTest(client=module.__name__),TemporaryDirectory() as d:
                p = Path(d)
                rows = []
                failure = HTTPError("test",400,"",{},None)
                self.addCleanup(failure.close)
                with mock.patch.multiple(module,CACHE=p,LOG=p/"receipt"),mock.patch.object(
                     module.time,"sleep"),mock.patch.object(module,"retrieve",side_effect=failure) as call:
                    with self.assertRaises(HTTPError):
                        module.batch(2012,ids,rows,True)
                    with self.assertRaisesRegex(ValueError,"unresolved"):
                        module.batch(2012,ids,rows,True)
                    self.assertEqual(call.call_count,1)
                    self.assertEqual(len(rows),1)

    def test_survey_bad_request(self):
        failure = HTTPError("test",400,"",{},None)
        self.addCleanup(failure.close)
        rows = []
        with TemporaryDirectory() as d:
            p = Path(d)
            with mock.patch.multiple(review_index,INDEX=p,LOG=p/"receipt"),mock.patch.object(
                 review_index.time,"sleep"),mock.patch.object(review_index,"urlopen",side_effect=failure) as call:
                args = ("proteins",2012,date(2012,1,1),date(2012,12,31),rows)
                with self.assertRaises(HTTPError):
                    review_index.get(*args,[],True)
                with self.assertRaisesRegex(ValueError,"unresolved"):
                    review_index.get(*args,[],True)
                self.assertEqual(call.call_count,1)
                self.assertEqual(len(rows),1)
