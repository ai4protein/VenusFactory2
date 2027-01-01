"""Reconstruct all five synthetic roles, including empty references, without a live service."""
import unittest
from random import Random
from unittest.mock import patch

import position_view as v
import matrix_review as m
from test_metadata_fields import DAY, Reader, article


def row(number="101"):
    item = article(number)
    summary = v.fields.describe(item, number, DAY, Reader)
    return dict(summary, reason="eligible"), item


def frame():
    start, original = row()
    data, articles, roster = [], [], []
    for role in v.ROLES:
        part = []
        for j in range(v.TRAIN.get(role, 48)):
            codes = []
            for side in range(2):
                n = str(1000 + len(data))
                key = v.order("article", n)
                data.append(dict(start, number=n, key=key))
                item = dict(original, id=n, pmid=n)
                if role == "title":
                    item["keywordList"] = {"keyword": ["word2"]}
                if role == "keyword" and side == 0:
                    item["keywordList"] = {"keyword": ["Protein", "proteins"]}
                articles.append((n, DAY, item))
                codes.append(key)
            part.append(dict(group=role + str(j // 2), role=role, support=codes[0], target=codes[1],
                             omit=role in v.HOLD and j % 5 == 0, order=v.order("pair", *codes)))
        roster.extend(sorted(part, key=lambda r: r["order"]))
    return dict(records=data, roster=roster), articles


class Mapping(unittest.TestCase):
    def test_readers(self):
        base, item = row()
        words, selected = v.positions(base, item)
        tokens = m.wordlist([item["abstractText"]])
        self.assertEqual(selected, m.recover(base["number"], tokens))
        self.assertEqual(v.old.word_shape.project(words, selected), m.features(tokens, selected))
        for role in v.ROLES:
            values = v.outcomes(role, item, words, selected, v.omitted())
            self.assertEqual(values, m.marks(item, role, tokens, selected, v.omitted()))
            self.assertEqual({selected[j] for j, value in enumerate(values) if value},
                             {0, 5, 17} if role == "title" else {4, 6})
        empty = dict(item, keywordList={"keyword": ["PROTEIN the proteins"]})
        self.assertEqual(sum(v.outcomes("fit", empty, words, selected, v.omitted())), 0)
        with self.assertRaises(ValueError):
            v.positions(base, dict(item, abstractText=item["abstractText"] + " more"))
        with self.assertRaises(ValueError):
            v.positions(base, dict(item, pmid="99"))
        with self.assertRaises(ValueError):
            m.recover("1", ["a", "A"] * 100)

    def test_nonascii_and_markup(self):
        rng = Random(2705)
        item = article()
        for _ in range(10):
            item["abstractText"] = ("<h4>Begin</h4><p>y<sub>2</sub>X θ β &alpha; Ａ1 &amp; A1</p>" +
                                    " ".join("".join(rng.choices("abB228σΦ！9X", k=6)) for j in range(120)) +
                                    "<h4>Keywords</h4>Word1")
            d = dict(v.fields.describe(item, "101", DAY, Reader), reason="eligible")
            words, selected = v.positions(d, item)
            tokens = m.wordlist(m.text.abstract(item))
            self.assertEqual([k[-1] for k in words], tokens)
            self.assertEqual(selected, m.recover("101", tokens))
            self.assertEqual(v.old.word_shape.project(words, selected), m.features(tokens, selected))
            self.assertNotIn("Word1", tokens)
            self.assertEqual(tokens[0], "y2X")

    def test_each_role(self):
        case, articles = frame()
        roster = case["roster"]
        with patch.object(v, "outcomes", side_effect=AssertionError), patch.object(m, "marks", side_effect=AssertionError):
            arrays = v.build(case, articles)
            self.assertEqual(arrays, m.readback(roster, reversed(articles)))
        self.assertEqual(len(arrays["groups"]), 879)
        for label, n in zip(v.PARTS, (1566, 96, 96), strict=True):
            with patch.object(v, "outcomes", wraps=v.outcomes) as reader:
                labels = v.build(case, iter(articles), label)
            self.assertEqual(reader.call_count, n)
            with patch.object(m, "marks", wraps=m.marks) as check:
                self.assertEqual(labels, m.readback(roster, reversed(articles), label))
            self.assertEqual(check.call_count, n)
            self.assertEqual(labels.keys(), arrays[label].keys())
            for idx, sides in labels.items():
                kind = roster[int(idx)]["role"]
                self.assertEqual(sides.keys(), arrays[label][idx].keys())
                for name, ys in sides.items():
                    if label != "teaching":
                        self.assertEqual(name, label)
                    expected = 3 if kind == "title" else (0 if (kind, name) == ("keyword", "support") else 2)
                    self.assertEqual((len(ys), sum(ys)), (80, expected))

    def test_edited_assignment(self):
        case, items = frame()
        for subset in ([items[0], *items], items[1:]):
            with self.assertRaises(ValueError):
                v.build(case, subset, "teaching")
        roster = case["roster"]
        with self.assertRaises(ValueError):
            v.assign(roster[::-1])
        with self.assertRaises(ValueError):
            v.assign(roster[:-1])
        roster[-1]["group"] = roster[0]["group"]
        with self.assertRaises(ValueError):
            v.assign(roster)


if __name__ == "__main__":
    unittest.main()
