"""Offline compatibility checks for database response envelopes."""

import json
import tempfile
import unittest
from pathlib import Path

from mcp_tools.tools.database._identifiers import split_identifiers
from mcp_tools.tools.database._responses import (
    download_response,
    error_response,
    query_response,
    read_preview,
)


class ResponseTests(unittest.TestCase):
    def test_single_multiple_and_empty_parameters_keep_their_types(self):
        for value, expected in [
            (" Entry-1 ", "Entry-1"),
            ("A, ", "A"),
            (", , A,,", "A"),
            ("A, A, B", ["A", "A", "B"]),
            (" A,, B, ", ["A", "B"]),
            ("  ", ""),
            (" ,, ", ",,"),
            ("Å, 甲", ["Å", "甲"]),
        ]:
            with self.subTest(value=value):
                self.assertEqual(split_identifiers(value), expected)

    def test_error_retains_unicode_and_omits_empty_advice(self):
        expected = {"status": "error", "file_info": None, "error": {"type": "missing", "message": "未找到"}}
        for advice in (None, ""):
            message = error_response("missing", "未找到", advice)
            self.assertIn("未找到", message)
            self.assertEqual(json.loads(message), expected)
        expected["error"]["suggestion"] = "换个词"
        self.assertEqual(json.loads(error_response("missing", "未找到", "换个词")), expected)

    def test_query_preserves_full_content_and_accepts_provider_converters(self):
        content = "αβγδ"
        marker = object()
        encoded = query_response(content, None, {"value": marker}, 0, "index", preview_length=2,
                                 serializer=lambda obj: "label" if obj is marker else None)
        self.assertEqual(json.loads(encoded), {
            "status": "success",
            "content": content,
            "content_preview": "αβ",
            "biological_metadata": {"value": "label"},
            "execution_context": {"query_time_ms": 0, "source": "index"},
        })
        separate = json.loads(query_response(content, "注意", None, 10, "archive", preview_length=1))
        self.assertEqual(separate["content_preview"], "注")
        self.assertEqual(separate["biological_metadata"], {})
        with self.assertRaises(TypeError):
            query_response(content, "", {"value": marker}, 10, "index", preview_length=0)

    def test_preview_limits_are_characters_and_invalid_bytes_are_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "record.txt"
            self.assertEqual(read_preview(str(p)), "")
            self.assertEqual(read_preview(directory), "")
            p.write_bytes("记录".encode("utf-8") + bytes([255]) + b"x" * 501)
            self.assertEqual(read_preview(str(p), 0), "")
            self.assertEqual(read_preview(str(p), 4), "记录\ufffdx")
            self.assertEqual(len(read_preview(str(p))), 500)

    def test_file_receipts_use_client_paths_and_measure_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            seen = []

            def client_path(path):
                seen.append(path)
                return "exports/" + Path(path).name

            def receipt(path):
                text = download_response(str(path), "字段名", None, 14, "archive",
                                         default_format="txt", preview_length=2, client_path=client_path)
                self.assertNotIn(directory, text)
                return json.loads(text)

            p = Path(directory) / "table.CSV"
            p.write_bytes("元,日".encode("utf-8"))
            self.assertEqual(receipt(p), {
                "status": "success",
                "file_info": {"file_path": "exports/table.CSV", "file_name": "table.CSV",
                              "file_size": 7, "format": "csv"},
                "content_preview": "字段",
                "biological_metadata": {},
                "execution_context": {"download_time_ms": 14, "source": "archive"},
            })
            absent = Path(directory) / "missing"
            self.assertEqual(receipt(absent)["file_info"], {
                "file_path": "exports/missing", "file_name": "missing", "file_size": 0, "format": "txt",
            })
            self.assertEqual(seen, [p, str(absent)])


if __name__ == "__main__":
    unittest.main()
