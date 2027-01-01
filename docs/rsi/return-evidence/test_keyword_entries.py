"""Null entries must not create words, change the order of known keys or hide other invalid types."""
from copy import deepcopy
import unittest

import matrix_review as second
import metadata_fields as first
import position_view as view
from test_metadata_fields import read, article


def record(values):
    return dict(article(), keywordList={"keyword": values})


class KeywordEntries(unittest.TestCase):
    def test_mixed(self):
        data = record([None, "  word4 ", "", "<b>Word6</b> and PROTEINS", None])
        before = deepcopy(data)
        self.assertEqual(first.keywords(data), ["word4", "Word6 and PROTEINS"])
        base = read(article())
        self.assertEqual(read(data), base)
        words, pick = view.positions(dict(base, reason="eligible"), data)
        other = second.wordlist([data["abstractText"]])
        for role in view.ROLES:
            source = view.outcomes(role, article(), words, pick, view.omitted())
            self.assertEqual(view.outcomes(role, data, words, pick, view.omitted()), source)
            self.assertEqual(second.marks(data, role, other, pick, view.omitted()), source)
        self.assertEqual(data, before)

    def test_empty(self):
        for fields in ([], [None], [None, "  "], ["<b></b>", None]):
            self.assertEqual(read(record(fields))["flags"], ["keywords"])
        self.assertEqual(first.keywords(record(["null", None])), ["null"])

    def test_other_types(self):
        for unexpected in (False, 0, ["a"], {}, 5.1):
            data = record([None, unexpected, "word4"])
            with self.assertRaises(ValueError):
                read(data)
            with self.assertRaises(ValueError):
                second.marks(data, "keyword", [], [], set())
        for group, key in (("pubTypeList", "pubType"), ("fullTextIdList", "fullTextId")):
            with self.assertRaises(ValueError):
                read(dict(article(), **{group: {key: [None]}}))


if __name__ == "__main__":
    unittest.main()
