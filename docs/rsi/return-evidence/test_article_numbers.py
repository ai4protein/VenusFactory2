"""Examples of publication number aliases. All numbers are artificial."""
import json
from unittest import TestCase

from archive_client import pack
from article_numbers import project
from calendar_days import members
from test_calendar_days import Q, reply


class ArticleNumbers(TestCase):
    def test_equal(self):
        for extra in (dict(pmid="11"),
                      dict(pmid="11", pmcid="PMC9", fullTextIdList={"fullTextId": ["PMC9"]})):
            raw = reply([11], extra=extra)
            self.assertEqual(project(raw), reply([11]))
            self.assertEqual(members(project(raw), Q)[1], ["11"])
            self.assertEqual(json.loads(raw)["resultList"]["result"][0]["pmid"], "11")

    def test_conflict(self):
        for extra in (dict(pmid="10"), dict(pmid="11", title="words"), dict(pmid="11", pmcid="abc"),
                      dict(pmid="11", pmcid="PMC9", fullTextIdList={"fullTextId": ["PMC8"]}),
                      dict(pmid="11", fullTextIdList={"fullTextId": ["many words"]}), {}):
            with self.assertRaises(ValueError):
                project(reply([11], extra=extra))

    def test_empty_and_wrong_source(self):
        self.assertEqual(members(project(reply([])), Q)[1], [])
        original = json.loads(reply([11], extra={"pmid": "11"}))
        original["resultList"]["result"][0]["source"] = "Other"
        with self.assertRaises(ValueError):
            project(pack(original))
