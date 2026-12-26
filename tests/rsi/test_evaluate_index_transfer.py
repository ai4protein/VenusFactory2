"""Synthetic checks for PubMed field projection and paired calibration estimates."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts.evidence_lab import evaluate_index_transfer as run, fetch_mesh_records as source


def panel():
    losses = {k: {str(j): [[1.0]*30 for _ in range(6)] for j in range(1, 7)} for k in run.METHODS}
    for path in losses[run.MAIN].values():
        path[5] = [.50]*30
    return dict(losses=losses, support=dict(pairs=30, groups=60, positive=10, negative=11))


class IndexTests(TestCase):
    def test_projection(self):
        blob = b"""<PubmedArticleSet><PubmedArticle><MedlineCitation IndexingMethod="Manual">
        <PMID>123</PMID><Article><ArticleTitle>A <i>test</i> protein</ArticleTitle>
        <Abstract>unused</Abstract></Article>
        <DateCompleted><Year>2009</Year></DateCompleted>
        <MeshHeadingList>
        <MeshHeading><DescriptorName MajorTopicYN="Y" UI="D1"/></MeshHeading>
        <MeshHeading><DescriptorName MajorTopicYN="N" UI="D2"/>
        <QualifierName MajorTopicYN="Y" UI="Q3"/></MeshHeading>
        <MeshHeading><DescriptorName MajorTopicYN="N" UI="D3"/></MeshHeading>
        </MeshHeadingList></MedlineCitation></PubmedArticle></PubmedArticleSet>"""
        data = source.project(blob)
        self.assertEqual(data, [dict(id="123", method="Manual", completed=2009,
                                    title="A test protein", descriptors=["D1"], qualified=["D2"])])
        self.assertNotIn(b"unused", source.encoded(data))
        with self.assertRaises(ValueError):
            source.project(blob.replace(b' UI="D2"', b""))

    def test_totals_and_cache(self):
        with TemporaryDirectory() as tmp, patch.object(source, "urlopen", side_effect=AssertionError):
            path = Path(tmp)
            for j, name in enumerate(source.QUARTERS):
                source.save(path/(name[:7].replace("/", "-")+".json"), source.encoded(
                    dict(period=name, total=1, ids=[str(j+1)])))
            annual = path/"2008.json"
            source.save(annual, source.encoded(dict(period="2008", total=4, ids=[])))
            self.assertEqual(source.identity(path), ["1", "2", "3", "4"])
            with self.assertRaisesRegex(ValueError, "Different"):
                source.save(annual, b"{}")

    def test_positive_sign(self):
        result = run.score(panel())
        self.assertTrue(result["adequate_support"])
        self.assertEqual(len(result["contrasts"]), 8)
        for v in result["contrasts"].values():
            self.assertEqual(v["pp"], .5)
            self.assertEqual(v["adjusted"], [.5, .5])
            self.assertEqual(v["leave_pair"], [.5, .5])
        data = panel()
        data["support"]["negative"] = 9
        self.assertFalse(run.score(data)["adequate_support"])

    def test_shape_and_matching(self):
        data = panel()
        data["losses"][run.MAIN]["1"][5] = [2.]*30
        result = run.score(data)
        self.assertAlmostEqual(result["contrasts"]["active_g1"]["pp"], .25)
        self.assertAlmostEqual(result["contrasts"]["zero"]["chain_se"], .25)
        for bad in (float("nan"), -1., True, 101):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                data["losses"]["zero"]["1"][3][15] = bad
                run.score(data)
        data = panel()
        data["losses"]["zero"]["1"][3].pop()
        with self.assertRaises(ValueError):
            run.score(data)
        other = deepcopy(panel())
        other["losses"].pop("keep")
        with self.assertRaises(ValueError):
            run.score(other)

    def test_blind_seal(self):
        with TemporaryDirectory() as tmp, patch.object(run, "inputs", return_value={"one": "value"}):
            base = Path(tmp)/"index"
            base.mkdir()
            old = base.parent/"generator-inheritance"
            old.mkdir()
            (old/"panel.json").touch()
            with self.assertRaisesRegex(ValueError, "assessed"):
                run.plan(base)
            (old/"panel.json").unlink()
            run.plan(base)
            run.validate(base)
            with self.assertRaisesRegex(ValueError, "change"):
                run.plan(base)
            with patch.object(run, "inputs", return_value={"one": "other"}), self.assertRaises(ValueError):
                run.validate(base)
