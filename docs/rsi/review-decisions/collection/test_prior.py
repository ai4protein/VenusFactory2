import unittest,json
import prior_screen as p
import past_reviews as c

class HistoricalTests(unittest.TestCase):
    def test_overlap(self):
        a="an anonymized title with enough long words to qualify"
        rows=[("x","q",a)]
        h=p.key(p.normalize(a))
        self.assertEqual(list(p.filter_titles(rows,set(),set())),rows)
        for history,probes in [({bytes.fromhex(h)},set()),(set(),{h})]:
            self.assertEqual(list(p.filter_titles(rows,history,probes)),[("x","q","")])
    def test_identity(self):
        data={"DOI":"10.1010/example","title":["An <em>anonymous</em> paper"],"relation":{"is-preprint-of":[{"id-type":"doi","id":"10.1002/CD000001.pub2"}]}}
        text=json.dumps(dict(message=data))
        out=c.parse(text,"10.1010/example")
        self.assertEqual(out["cds"],["cd000001"])
        self.assertEqual(out["titles"][0][0],p.key("an anonymous paper"))
        self.assertEqual(len(out["related"]),2)
        with self.assertRaises(ValueError):c.parse(text,"10.1010/other")
        self.assertNotIn("anonymous",json.dumps(out))
    def test_near(self):
        self.assertTrue(c.related(list("abcde"),list("abcd")))
        self.assertFalse(c.related(list("abcde"),list("abc")))
        self.assertTrue(c.related(list("abcdef"),list("abcdefghi")))
        self.assertFalse(c.related(list("abcdef"),list("abcdeghi")))
        self.assertFalse(c.related([],[]))
    def test_review_origins(self):
        self.assertEqual(len(p.synergy()),115)

if __name__=="__main__":
    unittest.main()
