"""Offline regression for a single malformed catalogue record inside a useful response."""

import json
from importlib import import_module
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from agent.graph import pi_retrieval as pi
from agent.graph.search_results import confirmed_empty, search_outcome

web = import_module("mcp_tools.tools.search.source.web_search")
GOOD = {"title": "目录 " + chr(0x1F4DA), "url": "https://example.invalid/archive", "doi": "10.0000/print"}
ODD = chr(0xD834)


def invoke(payload):
    tool = SimpleNamespace(invoke=lambda params: payload)
    return pi._invoke_search(tool, {"query": "archive"})


class TestSearchUTF8(TestCase):
    def test_damaged_record_does_not_drop_citable_siblings(self):
        for field in ("title", "url", "doi", "abstract", "authors", "metadata"):
            invalid = {"authors": [ODD], "metadata": {"snippet": ODD}}.get(field, GOOD.get(field, "text") + ODD)
            bad = {**GOOD, "title": "Damaged edition", field: invalid}
            payload = {"count": 2, "results": [bad, GOOD]}
            for fmt, body in (("object", payload), ("escaped", json.dumps(payload)),
                              ("literal", json.dumps(payload, ensure_ascii=False)),
                              ("wrapped", {"status": "success", "content": json.dumps(payload)})):
                with self.subTest(field=field, fmt=fmt):
                    raw = invoke(body)
                    raw.encode("utf-8")
                    self.assertEqual(search_outcome(raw), (False, [GOOD]))
                    self.assertFalse(confirmed_empty(raw))
                    self.assertEqual(payload["results"][0][field], invalid)

    def test_all_damaged_is_unavailable_not_a_confirmed_miss(self):
        raw = invoke({"results": [{"url": GOOD["url"] + ODD}]})
        self.assertEqual(search_outcome(raw), (False, []))
        self.assertFalse(confirmed_empty(raw))
        self.assertEqual(json.loads(raw)["results"][0]["url"], GOOD["url"] + ODD)

    def test_different_providers_keep_the_good_document_and_receipts(self):
        def provider(name, row):
            return SimpleNamespace(name=name, invoke=lambda params: {"results": [row]})

        names = ("query_pubmed", "query_semantic_scholar")
        tools = {names[0]: provider(names[0], GOOD),
                 names[1]: provider(names[1], {"url": GOOD["url"] + ODD, "title": "Bad"})}
        found, log, empty = pi._collect_searches(tools, [(name, {"query": "catalogue"}) for name in names])
        keys = []
        rows = pi._merge_records(found, names, 5, set(), publications=True, identities=keys)
        self.assertEqual(rows, [GOOD])
        self.assertEqual(len(keys), 1)
        self.assertEqual(len(log), 2)
        self.assertFalse(empty)
        json.dumps(log, ensure_ascii=False).encode("utf-8")
        self.assertTrue(search_outcome(log[0][2]).ok)
        self.assertFalse(search_outcome(log[1][2]).ok)

    def test_valid_cjk_and_paired_characters_round_trip(self):
        for escaped in (True, False):
            body = json.dumps({"results": [GOOD]}, ensure_ascii=escaped)
            self.assertEqual(invoke(body), body)
            self.assertEqual(search_outcome(body), (True, [GOOD]))

    def test_nonfinite_fields_are_not_published(self):
        for invalid in (float("nan"), float("inf"), float("-inf")):
            bad = {**GOOD, "metadata": {"rating": invalid}}
            receipt = invoke({"results": [GOOD, bad]})
            self.assertEqual(search_outcome(receipt), (False, [GOOD]))
            self.assertFalse(confirmed_empty(receipt))
            json.dumps(search_outcome(receipt).items, allow_nan=False, ensure_ascii=False).encode("utf-8")

    def test_utf8_survivor_is_persistable_as_section_evidence(self):
        from agent.graph.section_evidence import merge_section

        damaged = {**GOOD, "url": "https://example.invalid/" + ODD}
        outcome = search_outcome(invoke({"results": [damaged, GOOD]}))
        self.assertFalse(outcome.ok)
        found = {"a": outcome.items}
        aliases = []
        hits = pi._merge_records(found, ["a"], 5, set(), publications=True, identities=aliases)
        self.assertEqual(hits, [GOOD])
        rows, keys = merge_section([], [], hits, aliases)
        encoded = json.dumps([rows, keys], ensure_ascii=False).encode("utf-8")
        self.assertEqual(json.loads(encoded), [[GOOD], aliases])
        self.assertEqual(merge_section(rows, keys, hits, aliases), (rows, keys))

    def test_old_web_result_is_writable_as_utf8(self):
        bad = {**GOOD, "url": GOOD["url"] + ODD}
        payload = json.dumps([bad, GOOD])
        with patch.object(web, "_duckduckgo_search", return_value=payload), patch.object(web, "_tavily_search") as unused:
            answer = web.web_search("archive", source="duckduckgo")
        unused.assert_not_called()
        self.assertEqual([r["title"] for r in json.loads(answer.encode("utf-8"))], [GOOD["title"]])
