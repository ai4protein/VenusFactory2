"""The compatibility web API emits only a bounded JSON list of usable citations."""
import json
from datetime import datetime
from importlib import import_module
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

legacy = import_module("mcp_tools.tools.search.source.web_search")
QUERY = "archive catalogue"
INDEX = {"title": "目录", "url": "https://example.invalid/index", "source": "duckduckgo"}
BOOK = {"title": "Library", "url": "https://example.invalid/book", "source": "tavily"}


def document(**extra):
    return SimpleNamespace(metadata={**BOOK, **extra}, page_content="Archive text")


class TestLegacyWebCatalogue(TestCase):
    def fetch(self, source, *, ddg="[]", tavily=None, limit=5):
        self.calls = []

        def lookup(name, value):
            def invoke(query, max_results):
                self.calls.append((name, query, max_results))
                if isinstance(value, Exception):
                    raise value
                return value
            return invoke

        with patch.object(legacy, "_duckduckgo_search", lookup("duckduckgo", ddg)), patch.object(
            legacy, "_tavily_search", lookup("tavily", tavily)
        ):
            raw = legacy.web_search(QUERY, max_results=limit, source=source)
        self.assertIsInstance(raw, str)
        self.assertNotIn("private details", raw)
        result = json.loads(raw)
        self.assertIsInstance(result, list)
        return result

    def test_tavily_document_list_preserves_fields(self):
        book = document(published_date=datetime(2004, 1, 2), authors=["Author"])
        self.assertEqual(self.fetch("tavily", tavily=[book]), [
            {**BOOK, "authors": ["Author"], "year": "2004-01-02", "abstract": "Archive text"}
        ])
        self.assertEqual(self.calls, [("tavily", QUERY, 5)])

    def test_duckduckgo_json_list_preserves_nested_metadata(self):
        payload = json.dumps([{"metadata": INDEX, "page_content": "Printed index"}])
        rows = self.fetch("duckduckgo", ddg=payload)
        self.assertEqual(rows, [{**INDEX, "authors": [], "year": "", "abstract": "Printed index"}])
        self.assertEqual(self.calls, [("duckduckgo", QUERY, 5)])

    def test_legacy_json_and_explicit_abstract(self):
        rows = self.fetch("tavily", tavily=json.dumps([{**BOOK, "abstract": "Summary", "published": "1999"}]))
        self.assertEqual(rows, [{**BOOK, "authors": [], "year": "1999", "abstract": "Summary"}])

    def test_priority_duplicate_and_global_limit(self):
        ddg = json.dumps({"results": [INDEX]})
        extra = [document(**{**INDEX, "url": " HTTPS://EXAMPLE.INVALID/index"}), document(), document(title="Third")]
        rows = self.fetch("tavily, duckduckgo", ddg=ddg, tavily=extra, limit=2)
        self.assertEqual(self.calls, [("duckduckgo", QUERY, 2), ("tavily", QUERY, 2)])
        self.assertEqual([r["title"] for r in rows], ["目录", "Library"])
        self.assertEqual(rows[0]["url"], INDEX["url"])

    def test_failed_provider_does_not_discard_another_result(self):
        self.assertEqual(self.fetch("duckduckgo,tavily", ddg=PermissionError("private details"),
                                    tavily=[document()])[0]["title"], "Library")
        self.assertEqual(self.fetch("duckduckgo,tavily", ddg=json.dumps([INDEX]),
                                    tavily=RuntimeError("private details"))[0]["title"], "目录")

    def test_denial_never_activates_unrequested_sources(self):
        result = self.fetch("tavily", ddg=json.dumps([INDEX]), tavily=PermissionError("private details"))
        self.assertEqual(result, [])
        self.assertEqual(self.calls, [("tavily", QUERY, 5)])

    def test_malformed_selector_does_not_match_by_substring(self):
        self.assertEqual(self.fetch("not_tavily", tavily=[document()]), [])
        self.assertEqual(self.calls, [])

    def test_invalid_limits_do_not_call_providers(self):
        for limit in (0, -1, True):
            with self.subTest(limit=limit):
                self.assertEqual(self.fetch("duckduckgo,tavily", tavily=[document()], limit=limit), [])
                self.assertEqual(self.calls, [])

    def test_failure_envelope_cannot_contribute_even_with_results(self):
        for failure in ({"error": "private details"}, {"errors": ["private details"]},
                        {"message": "Permission denied"}, {"success": False}, {"status": "unavailable"}):
            with self.subTest(failure=failure):
                ddg = json.dumps({"results": [INDEX], **failure})
                self.assertEqual(self.fetch("duckduckgo", ddg=ddg), [])

    def test_error_rows_cannot_be_cited(self):
        bad = [dict(INDEX, status="failed"), {"error": "private details", "metadata": INDEX},
               {"metadata": dict(INDEX, errors=["private details"])}]
        rows = self.fetch("duckduckgo,tavily", ddg=json.dumps(bad + [INDEX]),
                          tavily=[document(success=False), document()])
        self.assertEqual([r["title"] for r in rows], ["目录", "Library"])

    def test_title_about_an_error_is_not_a_control_field(self):
        rows = self.fetch("tavily", tavily=[document(title="Error reporting in printed catalogues")])
        self.assertEqual(rows[0]["title"], "Error reporting in printed catalogues")

    def test_damaged_records_cannot_hide_other_books(self):
        bad = [document(title=[]), document(title="  "), document(url=34), document(authors=[object()])]
        rows = self.fetch("duckduckgo,tavily", ddg="{", tavily=bad + [document()])
        self.assertEqual(rows, [{**BOOK, "authors": [], "year": "", "abstract": "Archive text"}])

    def test_different_links_with_same_title_are_distinct(self):
        records = [document(), document(url="https://example.invalid/second")]
        self.assertEqual(len(self.fetch("tavily", tavily=records)), 2)

    def test_mixed_plain_and_wrapped_json_preserve_priority(self):
        rows = self.fetch("duckduckgo,tavily", ddg=json.dumps([INDEX]),
                          tavily={"results": [{**BOOK, "snippet": "Book text"}]})
        self.assertEqual([r["abstract"] for r in rows], ["", "Book text"])

    def test_distinct_resources_keep_path_query_and_fragment_case(self):
        for suffix in ("/Card", "/index?key=Card", "/index#Card"):
            with self.subTest(suffix=suffix):
                upper = "https://example.invalid" + suffix
                lower = upper.lower()
                rows = self.fetch("duckduckgo,tavily", ddg=json.dumps([{**BOOK, "url": upper}]),
                                  tavily=[document(url=lower)])
                self.assertEqual([r["url"] for r in rows], [upper, lower])

    def test_same_url_distinct_titles_keep_both_sources(self):
        first = {**INDEX, "url": BOOK["url"], "page_content": "Earlier description"}
        rows = self.fetch("duckduckgo,tavily", ddg=json.dumps([first]), tavily=[document()])
        self.assertEqual([r["title"] for r in rows], [INDEX["title"], BOOK["title"]])
        self.assertEqual([r["abstract"] for r in rows], ["Earlier description", "Archive text"])
        self.assertEqual([r["source"] for r in rows], ["duckduckgo", "tavily"])

    def test_true_empty_is_empty(self):
        self.assertEqual(self.fetch("duckduckgo,tavily", ddg='{"results":[]}', tavily=[]), [])
