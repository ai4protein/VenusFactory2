from copy import deepcopy
import json
from unittest import TestCase

import check_sample as checks


class PublishedStop(TestCase):
    def test_record(self):
        self.assertEqual(checks.audit(), (1213, 1280, tuple(checks.SIZES)))

    def test_reject_mistaken_conclusion_or_inconsistent_partition(self):
        item = json.loads((checks.HERE / "intake.json").read_bytes())
        for group, key, value in (("sample", "sufficient", True), ("sample", "unmet", []),
                                  ("sample", "total", 1280), ("source", "rows", 86082),
                                  ("source", "deposits", 35993)):
            edited = deepcopy(item)
            edited[group][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                checks.verify(edited)

    def test_do_not_fold_the_two_inventories_together(self):
        item = json.loads((checks.HERE / "intake.json").read_bytes())
        del item["flow"]["sources"]["additional_intake"]
        with self.assertRaises(ValueError):
            checks.verify(item)
