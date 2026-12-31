"""Exercise public score checks without accessing any submitted edits or assessments."""
from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
import struct
import unittest
from unittest.mock import patch
import zlib

import read_paired as reader


def example(value):
    groups = [j // 2 for j in range(48)]
    omit = [j % 2 == 0 for j in range(48)]
    role = dict(pairs=48, journals=24, retained=24, retained_journals=24)
    tests, histories = [], {}
    special = {"ranking": ["D2_vs_shared"], "judgment": ["J2_vs_shared"], "history": ["L2_vs_shared"],
               "active": ["N_vs_static", "N_vs_shared"]}
    mean = value / 80
    intervals = dict.fromkeys(("writer", "journal", "crossed"), dict(lower=mean, low95=mean, high95=mean))
    deleted = dict(low=mean, high=mean, positive=value > 0)
    for group, size in reader.GROUPS.items():
        names = iter(special.get(group, []))
        for i in range(size):
            name = next(names, group + str(i))
            checks = dict.fromkeys(("effect", "authors", "unaffected", "leave_out", "quantiles"), value > 0)
            lower = 0.005 if name in reader.THRESHOLDS else 0.0
            row = dict(name=name, group=group, first_six=mean, last_six=mean, estimate=mean, no_shared_author=mean,
                       lower_limit=lower, omit_writer=deleted, omit_journal=deleted, passed=value > 0,
                       checks=checks, intervals=intervals)
            tests.append(row)
            histories[name] = dict(pairs=[48 if value else 0] * 12, empty_draws=0 if value else 50000,
                                   excluded=[] if value else ["leave_out", "unaffected", "quantiles"])
    report = dict(pairs=48, groups=24, reduced_pairs=24, reduced_groups=24, endpoint="keyword", tests=tests)
    raw = struct.pack("<h", value) * 12 * 48 * 60
    compressed = b64encode(zlib.compress(raw)).decode()
    table = dict(shape=[12, 48, 60], format="int16-le-zlib-base64", unit=80, role="keyword", groups=groups,
                 omit=omit, digest=sha256(raw).hexdigest(), differences=compressed, comparisons=list(histories))
    return table, report, role, histories


class SimpleReader(unittest.TestCase):
    def test_zero_gains_and_losses(self):
        for value in (-3, 0, 1, 320):
            reader.paired_effects(*example(value))

    def test_wrong_input_data(self):
        table, panel, role, history = example(1)
        for change in (dict(unit=16), dict(shape=[12, 48, 59]), dict(differences="eA=="),
                       dict(digest="0" * 64), dict(omit=[0, 1] * 24), dict(groups=[0] * 48),
                       dict(comparisons=["same"] * 60)):
            with patch.dict(table, change), self.assertRaises(ValueError):
                reader.paired_effects(table, panel, role, history)
        with patch.dict(role, retained_journals=23), self.assertRaises(ValueError):
            reader.paired_effects(table, panel, role, history)
        with self.assertRaises(ValueError):
            reader.paired_effects(*example(321))

    def test_wrong_outcome(self):
        table, panel, role, histories = example(1)
        row = panel["tests"][0]
        bad = {"estimate": 0, "first_six": 0, "last_six": 0, "no_shared_author": 0,
               "omit_writer": {}, "omit_journal": {}, "intervals": {}, "passed": False,
               "lower_limit": 0.0, "checks": {}}
        for key, value in bad.items():
            with self.subTest(field=key), patch.dict(row, {key: value}), self.assertRaises(ValueError):
                reader.paired_effects(table, panel, role, histories)
        for counts in ([47] * 12, [0] * 12, [48] * 11):
            wrong = deepcopy(histories)
            wrong[row["name"]]["pairs"] = counts
            with self.assertRaises(ValueError):
                reader.paired_effects(table, panel, role, wrong)


if __name__ == "__main__":
    unittest.main()
