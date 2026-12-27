import unittest
from test_screen import sample
import audit
from passages import parse


class Stricter(unittest.TestCase):
    def test_same(self):
        self.assertEqual(parse(sample(),"PMC7"),audit.strict(sample(),"PMC7"))

    def test_nested_pointer(self):
        ref=b'<xref ref-type="table" rid="X1">Table 1</xref>'
        fig=b'<fig><caption>'+ref+b'</caption></fig>'
        for raw,expected in [(sample().replace(ref,fig),"too_few_targets"),
                             (sample().replace(ref,ref+fig),"used")]:
            self.assertEqual(audit.strict(raw,"PMC7")[0],expected)
            self.assertNotEqual(parse(raw,"PMC7")[0],expected)

    def test_standalone_remainder(self):
        for text in (b' Table3 ',b' 3',b' and 2',b' - 3'):
            raw=sample().replace(b'</xref></p>',b'</xref>'+text+b'</p>')
            self.assertEqual(audit.strict(raw,"PMC7")[0],"too_few_targets")

    def test_cells(self):
        raw=sample().replace(b'<td>21</td>',b'<td/>')
        self.assertEqual(audit.strict(raw,"PMC7")[0],"empty_cells")
        self.assertEqual(parse(raw,"PMC7")[0],"used")
