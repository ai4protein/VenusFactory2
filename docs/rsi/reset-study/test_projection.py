from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import eligibility
import frame
import reset_projection as p

ENTRY = """<PubmedArticle><MedlineCitation IndexingMethod="Manual">
<PMID>99</PMID><Article><ArticleTitle>Protein document</ArticleTitle></Article>
<MeshHeadingList>
  <MeshHeading><DescriptorName UI="X1" MajorTopicYN="N">Example</DescriptorName>
  <QualifierName MajorTopicYN="Y" AutoHM="Y">Auto qualifier</QualifierName></MeshHeading>
  <MeshHeading><DescriptorName UI="X2" MajorTopicYN="N">Another</DescriptorName>
  <QualifierName MajorTopicYN="Y">Manual qualifier</QualifierName></MeshHeading>
  <MeshHeading><DescriptorName UI="X3" MajorTopicYN="Y" AutoHM="Y">Auto heading</DescriptorName></MeshHeading>
</MeshHeadingList></MedlineCitation></PubmedArticle>"""


def xml(*entries):
    return ("<PubmedArticleSet>"+"".join(entries)+"</PubmedArticleSet>").encode()


class Projection(TestCase):
    def test_reconcile(self):
        v = eligibility.by_year({1990:["2","3","7"],1991:["2","3","4"]},{"2"})
        self.assertEqual((v["annual"],v["unique"],v["possible"]),(6,4,2))
        self.assertFalse(v["proceed"])
        self.assertTrue(eligibility.by_year({1990:list(range(16036))},set())["proceed"])
        with self.assertRaisesRegex(ValueError,"duplicate"):
            eligibility.by_year({1991:["2","2"]},set())

    def test_manual_qualifiers_only(self):
        rows, answers = p.project(xml(ENTRY),["99"])
        self.assertEqual(len(rows[0]["topics"]),2)
        self.assertCountEqual(answers[0],[[False,False],[True,False]])
        self.assertNotIn("Example",str(rows))
        self.assertNotIn("Protein document",str(rows))
        self.assertNotIn("MajorTopicYN",str(rows))
        self.assertEqual(rows,p.project(xml(ENTRY.replace('MajorTopicYN="Y"','MajorTopicYN="N"')),["99"])[0])
        missing = ENTRY.replace('MajorTopicYN="Y">Manual','>Manual')
        rows,answers = p.project(xml(missing),["99"])
        self.assertFalse(rows[0]["complete"])
        self.assertIsNone(answers[0])

    def test_opaque_binding(self):
        with self.assertRaisesRegex(ValueError,"incomplete"):
            p.project(xml(ENTRY),["88"])
        with self.assertRaisesRegex(ValueError,"repeated"):
            p.project(xml(ENTRY,ENTRY),["99"])
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            for part in ("inputs","sealed","receipts"):
                (folder/part).mkdir()
            with patch.object(frame,"fetch",return_value=p.project(xml(ENTRY),["99"])) as fetch:
                old = p.store(folder,"file",["99"])
                self.assertEqual(p.store(folder,"file",["99"]),old)
                self.assertEqual(fetch.call_count,1)
                with self.assertRaisesRegex(ValueError,"changed"):
                    p.store(folder,"file",["98"])
                (folder/"inputs"/"file").write_bytes(b"[]")
                with self.assertRaisesRegex(ValueError,"changed"):
                    p.store(folder,"file",["99"])
