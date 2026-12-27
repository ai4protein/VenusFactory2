"""Checks on aggregate-only inputs, with no use of the retrieved corpus."""
from copy import deepcopy
import unittest
from xml.etree.ElementTree import fromstring

from attrition import structure, subset
from campaign import FILES
from recount import evaluate
from source import ROOT, sha


def simulated():
    scores = [[1,2,1],[0,1,0],[1,1,1],[0,2,1],[1,1,1],[0,1,0]]
    window = dict(n=2, scores=scores, partial=0, split=1)
    return dict(sources={n:sha((ROOT/n).read_bytes()) for n in FILES},
                selected=1, roster={"counts":{"6":1}}, status={"complete":1},
                documents={"used":3}, component=[0], groups=[[deepcopy(window) for _ in range(3)]],
                events={"search":{"start":1,"success":1},"xml":{"start":4,"success":3,"failed":1}},
                failures=[["xml","HTTPError",500,1]])


class Recount(unittest.TestCase):
    def test_report(self):
        analysis = evaluate(simulated())
        report = analysis["summary"]
        self.assertFalse(report["advance"])
        self.assertEqual(analysis["diagnostic"], {"status":"insufficient_components"})
        self.assertEqual(report["windows"][1]["methods"]["caption"]["uniform"], "1/2")
        self.assertEqual(analysis["tables"]["primary"]["fixed"]["all"][2][2], 1)
        self.assertEqual(analysis["tables"]["primary"]["unique"]["all"][1][1], 1)

    def test_invalid(self):
        for name, candidate in (("selected", 2), ("component", [1]), ("failures", []),
                                ("groups", []), ("sources", {})):
            data = simulated()
            data[name] = candidate
            with self.assertRaises(ValueError):
                evaluate(data)

    def test_invalid_scores(self):
        for bad in ([1,2,0],[0,0,0],[0,2,0],[0,1,1],[True,2,1],[0,3,1]):
            data = simulated()
            data["groups"][0][0]["scores"][0] = bad
            with self.assertRaises(ValueError):
                evaluate(data)

    def test_loss_bins(self):
        def frame(s):
            return fromstring('<article-meta><contrib-group><contrib contrib-type="author">'
                              +s+'</contrib></contrib-group></article-meta>')
        sample = "<surname>Example</surname><given-names>Tester</given-names>"
        self.assertEqual(structure(frame("<name>"+sample+"</name>")), "unexpected_key")
        self.assertEqual(structure(frame("<string-name>"+sample+"</string-name>")), "string_both_tags")
        self.assertEqual(structure(frame("<name-alternatives><name>"+sample+"</name></name-alternatives>")),
                         "alternative_both_tags")
        self.assertEqual(structure(frame("<collab/>")), "collective")

    def test_loss_subset(self):
        trace = []
        for label in ("xml-15-0-3", "xml-16-0-0", "xml-12-1-1", "frame", "search"):
            trace.extend([dict(label=label,event="success",digest="x"),
                          dict(label=label,event="classified",reason="author")])
        self.assertEqual(subset(trace), [(15,3,"x")])
