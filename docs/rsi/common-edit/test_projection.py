"""No real article data. Each synthetic role can be detected independently."""
from unittest.mock import patch
import unittest

import projection as pr
from test_article_frame import Reader, inputs


def item(number="101"):
    row = inputs()
    row.find("MedlineCitation/PMID").text = number
    row.find(".//Keyword").text = "WORD2 and Word5!"
    row.find(".//ArticleTitle").text = "The first word0 here and word15 at word27"
    data = pr.m.describe(row, number, 2024, Reader)
    return dict(data, reason="eligible"), row


def frame():
    data, example = item()
    rows, streams, roster = [], [], []
    for role in pr.ROLES:
        part = []
        for j in range(pr.TRAIN.get(role, 48)):
            locations = []
            for _ in range(2):
                n = str(1000 + len(rows))
                key = pr.m.order("article", n)
                rows.append(dict(data, number=n, key=key))
                locations.append(key)
                obj = inputs()
                obj.find("MedlineCitation/PMID").text = n
                obj.find(".//Keyword").text = example.find(".//Keyword").text
                obj.find(".//ArticleTitle").text = example.find(".//ArticleTitle").text
                streams.append((n, 2024, obj))
            part.append(dict(role=role, group=role + str(j), support=locations[0], target=locations[1],
                             omit=False, order=pr.m.order("pair", *locations)))
        roster.extend(sorted(part, key=lambda r: r["order"]))
    return dict(records=rows, roster=roster), streams


class Training(unittest.TestCase):
    def test_missing_keyword_rejected(self):
        row, article = item()
        words, take = pr.positions(row, article)
        article.find(".//KeywordList").set("Owner", "OTHER")
        with self.assertRaises(ValueError):
            pr.outcomes("keyword", article, words, take, pr.omitted())
        self.assertEqual(sum(pr.outcomes("title", article, words, take, pr.omitted())), 3)

    def test_reference_and_first_form(self):
        row, article = item()
        words, take = pr.positions(row, article)
        self.assertEqual(len(words), 80)
        for role in pr.ROLES:
            outcomes = pr.outcomes(role, article, words, take, pr.omitted())
            self.assertEqual({take[k] for k in range(80) if outcomes[k]}, {0, 15, 27} if role == "title" else {2, 5})
        article.find(".//Keyword").text = "THE, very"
        self.assertEqual(sum(pr.outcomes("fit", article, words, take, pr.omitted())), 0)
        article.find(".//Keyword").text = "the"
        self.assertEqual(pr.outcomes("fit", article, [(0, 0, 3, "the")], [0], pr.omitted()), [0])
        with self.assertRaises(ValueError):
            pr.outcomes("unknown", article, words, take, pr.omitted())

    def test_changed_source(self):
        row, article = item()
        article.find(".//AbstractText").text += " DIFFERENT"
        with self.assertRaises(ValueError):
            pr.positions(row, article)
        with self.assertRaises(ValueError):
            pr.positions(dict(row, number="99"), article)

    def test_roles(self):
        case, entries = frame()
        with patch.object(pr, "outcomes", side_effect=AssertionError):
            material = pr.build(case, iter(entries))
        self.assertEqual(len(material["groups"]), 159)
        for k, n in zip(pr.PARTS, (126, 96, 96), strict=True):
            self.assertEqual(sum(map(len, material[k].values())), n)
            with patch.object(pr, "outcomes", wraps=pr.outcomes) as calculate:
                labels = pr.build(case, reversed(entries), k)
            self.assertEqual(calculate.call_count, n)
            self.assertEqual(labels.keys(), material[k].keys())
            for index, sides in labels.items():
                self.assertEqual(sides.keys(), material[k][index].keys())
                for side, column in sides.items():
                    self.assertEqual(sum(column), 3 if int(index) >= 111 else 2)
                    if k != "teaching":
                        self.assertEqual(side, k)

    def test_missing_or_repeated(self):
        case, entries = frame()
        for batch in (entries[:-1], [entries[0]] + entries):
            with self.assertRaises(ValueError):
                pr.build(case, batch)
        with self.assertRaises(ValueError):
            pr.assign(case["roster"][::-1])
        with self.assertRaises(ValueError):
            pr.assign(case["roster"][:-1])
        case["roster"][-1]["group"] = case["roster"][0]["group"]
        with self.assertRaises(ValueError):
            pr.assign(case["roster"])


if __name__ == "__main__":
    unittest.main()
