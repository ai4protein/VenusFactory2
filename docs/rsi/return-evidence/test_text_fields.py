"""Only synthetic markup enters these checks."""
import unittest

import text_fields as m


class Material(unittest.TestCase):
    def lines(self, words):
        return m.abstract({"abstractText": words})

    def test_abstract(self):
        source = "<h4>First</h4><p>A <b>new</b> item.</p><h4>Next</h4>B<SUB>2</SUB>Y &amp; A"
        self.assertEqual(self.lines(source), ["A new item.", "B2Y & A"])
        self.assertEqual(self.lines("q<br/>r\ns"), ["q", "r", "s"])
        self.assertEqual(m.clean("This <b>ka</b><i>ta</i> &lt; signs."), "This kata < signs.")
        self.assertEqual(m.clean("<h4>Text</h4>"), "Text")
        self.assertEqual(m.clean("A &alpha; &#x3c0;"), "A α π")
        self.assertEqual(self.lines(None), [])

    def test_not_a_header(self):
        for body in ("X key words in tables", "phrase key1word: C", "Words: body", "X < 7 and y > 4"):
            self.assertEqual(self.lines(body), [body])
        self.assertEqual(self.lines("X notkeywords: retained"), ["X notkeywords: retained"])

    def test_no_appended_keywords(self):
        for marker in ("KEYWORDS:", "<b>Key Words:</b>", "<h4>Keywords</h4>", "<j:label>Keyword</j:label>",
                       "\n Key words：", "<br>keyword :"):
            self.assertEqual(self.lines("Sentence. " + marker + " kept hidden<p>more"), ["Sentence."])

    def test_no_external_content(self):
        self.assertEqual(self.lines("<script src='example'>z</script>data<style>a</style>"), ["data"])
        self.assertEqual(self.lines("<j:p>one</j:p><j:p>two</j:p>© 2000"), ["one", "two"])
        self.assertEqual(self.lines("A &amp; B. <a href='#'>link</a>"), ["A & B. link"])
        self.assertEqual(self.lines("One\nCopyright 2019\nTwo"), ["One", "Two"])
        with self.assertRaises(ValueError):
            m.clean({"nested": True})


if __name__ == "__main__":
    unittest.main()
