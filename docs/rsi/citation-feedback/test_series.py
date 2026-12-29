"""End-to-end mock collection, replay, mask separation and tamper rejection."""

from contextlib import ExitStack
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import access_xml
import open_data
import projection
import series
from check_series import valid_phase
from identity import key
from pairs import Roster
from test_markup import example
from transport import lines, pack, write


def fixture():
    rows = {}
    xmls = {}
    for i in range(5):
        tree, r = example(12)
        late = i >= 3
        year = "2023" if late else "2020"
        r.update(
            c="PMC" + str(900 + i),
            i=str(600 + i),
            date=year + "-01-0" + str(i + 1),
            serials=["20493630" if late else "12345679"],
        )
        r["d"] = key("10.0000/sample" + str(i))
        tree.find(".//issn").text = r["serials"][0]
        tree.find(".//year").text = year
        tree.find(".//given-names").text = "Fictional person " + str(i)
        for z in tree.findall(".//article-id"):
            z.text = {"pmid": r["i"], "pmcid": r["c"], "doi": "10.0000/sample" + str(i or 8)}[
                z.get("pub-id-type")
            ]
        for z in tree.findall("back/ref-list//article-title"):
            z.text += " example" + str(i)
        rows[i] = r
        xmls[r["c"]] = ET.tostring(tree)
    return Roster(rows, {0: (0, (0, 1, 2)), 1: (1, (3, 4))}, frozenset(range(64))), xmls


class Integration(unittest.TestCase):
    def test_collection_and_replay_do_not_read_an_answer(self):
        roster, xmls = fixture()
        with ExitStack() as stack:
            root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            loc = dict(PRIVATE=root, DESIGN=root / "features", ANSWERS=root / "keys")
            files = dict(
                LOCK=root / "plan",
                LOGS=[root / "log0", root / "log1"],
                OUTPUTS=[root / "r0", root / "r1"],
            )
            stack.enter_context(patch.multiple(projection, **loc))
            stack.enter_context(patch.multiple(series, **loc, **files))
            stack.enter_context(patch.object(series, "load", lambda: list(roster.records.values())))
            stack.enter_context(patch.object(series, "schedule", lambda _: roster))
            stack.enter_context(patch.object(series, "fingerprints", lambda: {}))
            reader = open_data.CloudReader
            stack.enter_context(patch.object(access_xml, "SPACE", 0.01))
            calls = []

            def mock(code):
                calls.append(code)
                return xmls[code]

            stack.enter_context(
                patch.object(open_data, "CloudReader", lambda *args: reader(*args, request_fn=mock))
            )
            real_read = Path.read_bytes

            def public_only(p):
                self.assertNotEqual(p.parent, projection.ANSWERS, "sealed positions accessed")
                return real_read(p)

            stack.enter_context(patch.object(Path, "read_bytes", public_only))
            config = dict(code={}, plan=roster.public())
            write(series.LOCK, config)
            a = series.collect(0, True)
            self.assertEqual(len(a.accepted), 1)
            b = series.collect(1, True)
            self.assertEqual(len(b.accepted), 2)
            series.collect(1, False)
            self.assertEqual(len(calls), 5)
            for phase in range(2):
                ledger = lines(series.LOGS[phase])
                doc = json.loads(series.OUTPUTS[phase].read_bytes())
                self.assertEqual(valid_phase(config, phase, doc, ledger)[1], 1)
                self.assertNotIn(b"positions", pack(doc))
                broken = copy.deepcopy(doc)
                idx = broken["membership"][0]["papers"][0][1]
                idx[0] = idx[1]
                with self.assertRaises(ValueError):
                    valid_phase(config, phase, broken, ledger)
            corrupted = next(projection.DESIGN.glob("*.json"))
            corrupted.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                series.collect(1, False)


if __name__ == "__main__":
    unittest.main()
