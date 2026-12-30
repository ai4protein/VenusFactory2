"""Transport errors must not become downloaded evidence or erase earlier results."""

import json
import urllib.error
from io import BytesIO

import pytest

from mcp_tools.common.results import tool_output_indicates_failure
from mcp_tools.tools.database.kegg import kegg_operations as api, kegg_rest as rest


def serve(monkeypatch, body, status=200, content_type="text/plain"):
    def reply(url, timeout):
        assert url.startswith(rest.BASE_URL) and timeout > 0
        if isinstance(body, Exception):
            raise body
        stream = BytesIO(body)
        stream.status = status
        stream.headers = {"Content-Type": content_type}
        return stream
    monkeypatch.setattr(rest.urllib.request, "urlopen", reply)


def check_failure(raw, kind):
    data = json.loads(raw)
    assert data["status"] == "error"
    assert data["error"]["type"] == kind
    assert data["file_info"] is None
    assert "content" not in data and "content_preview" not in data
    failure, message = tool_output_indicates_failure(raw)
    assert failure and message and "detail-from-upstream" not in raw
    return message


@pytest.mark.parametrize("fault,expected", [
    (urllib.error.HTTPError("https://example.invalid/", 429, "detail-from-upstream", {}, None), "429"),
    (urllib.error.HTTPError("https://example.invalid/", 503, "detail-from-upstream", {}, None), "503"),
    (urllib.error.HTTPError("https://example.invalid/", 404, "detail-from-upstream", {}, None), "404"),
    (urllib.error.URLError("detail-from-upstream"), "unavailable"),
    (urllib.error.URLError(TimeoutError("detail-from-upstream")), "timed out"),
    (TimeoutError("detail-from-upstream"), "timed out"),
    (ConnectionResetError("detail-from-upstream"), "unavailable"),
])
def test_failed_transfer_does_not_create_or_replace_the_output(monkeypatch, tmp_path, fault, expected):
    serve(monkeypatch, fault)
    for previous in (None, b"earlier result"):
        path = tmp_path / "metadata.txt"
        if previous:
            path.write_bytes(previous)
        raw = api.download_kegg_info_by_database("compound", str(path))
        message = check_failure(raw, "DownloadError")
        assert expected in message.lower()
        assert "suggestion" not in json.loads(raw)["error"]
        assert (path.read_bytes() if path.exists() else None) == previous
    assert expected in check_failure(api.query_kegg_info_by_database("compound"), "QueryError").lower()


@pytest.mark.parametrize("body,code,mime", [
    (b"partial", 206, "text/plain"),
    (b"detail-from-upstream", 200, "text/html; charset=utf-8"),
    (b"\xef\xbb\xbf  <!DOCTYPE HTML><html>detail-from-upstream", 200, "text/plain"),
    (b"<html lang='en'>detail-from-upstream", 200, "text/plain"),
    (b"Error: detail-from-upstream", 200, "text/plain"),
    (b"URL error: detail-from-upstream", 200, "text/plain"),
    (b"HTTP 503: detail-from-upstream", 200, "text/plain"),
    (b"\xff", 200, "text/plain"),
    (b"", 200, "text/plain"),
    (b"temporarily unavailable", 200, "text/plain"),
])
def test_invalid_release_info_is_never_written(monkeypatch, tmp_path, body, code, mime):
    serve(monkeypatch, body, code, mime)
    path = tmp_path / "metadata.txt"
    check_failure(api.download_kegg_info_by_database("compound", str(path)), "DownloadError")
    assert not path.exists()


@pytest.mark.parametrize("operation", ["list", "find", "get", "conv", "link", "ddi"])
def test_http_failures_are_not_normal_text_for_any_operation(monkeypatch, operation):
    serve(monkeypatch, urllib.error.HTTPError("https://example.invalid/", 400, "detail-from-upstream", {}, None))
    with pytest.raises(RuntimeError, match="400") as e:
        rest.kegg_request(operation, "sample")
    assert "detail-from-upstream" not in str(e.value)


@pytest.mark.parametrize("body", [b"", b"C00001\tWater; H2O\n"])
def test_valid_empty_and_nonempty_searches_keep_the_existing_response(monkeypatch, tmp_path, body):
    serve(monkeypatch, body)
    path = tmp_path / "results.txt"
    raw = api.download_kegg_find_by_database("compound", "H2O", str(path))
    assert json.loads(raw)["status"] == "success"
    assert not tool_output_indicates_failure(raw)[0]
    assert path.read_text(encoding="utf-8") == body.decode()


def test_malformed_search_is_not_a_valid_empty_result(monkeypatch, tmp_path):
    serve(monkeypatch, b"gateway response instead of a table")
    path = tmp_path / "results.txt"
    check_failure(api.download_kegg_find_by_database("compound", "H2O", str(path)), "DownloadError")
    assert not path.exists()


def test_existing_endpoint_imports_and_keyword_aliases(monkeypatch):
    from mcp_tools.tools.database.kegg import kegg_api
    assert all(callable(getattr(kegg_api, name)) for name in kegg_api.__all__ if not name.endswith("URL"))
    serve(monkeypatch, b"compound  KEGG COMPOUND\n          Release 1.0\n")
    assert json.loads(kegg_api.query_kegg_info("compound"))["status"] == "success"
    serve(monkeypatch, b"ENTRY       C00001\nNAME        Water\n///\n")
    assert json.loads(kegg_api.query_kegg_get("C00001", option=None))["status"] == "success"


def test_database_counts_without_a_release_label_are_valid(monkeypatch, tmp_path):
    body = b"compound    Example\ncpd         1,234 entries\nLinked DB   example\n"
    serve(monkeypatch, body)
    dest = tmp_path / "info.txt"
    raw = api.download_kegg_info_by_database("compound", str(dest))
    assert json.loads(raw)["status"] == "success"
    assert dest.read_text(encoding="utf-8") == body.decode()


def test_image_download_preserves_bytes(monkeypatch, tmp_path):
    from base64 import b64decode
    image = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII=")
    serve(monkeypatch, image, content_type="image/png")
    path = tmp_path / "example.png"
    raw = api.download_kegg_entry_by_id("C00001", str(path), format="image")
    data = json.loads(raw)
    assert data["status"] == "success" and data["file_info"]["file_size"] == len(image)
    assert path.read_bytes() == image and "\ufffd" not in data["content_preview"]
    assert not tool_output_indicates_failure(raw)[0]


@pytest.mark.parametrize("body", [b"failure", b"<html>gateway</html>", b"\x89PNG\r\n\x1a\n"])
def test_invalid_image_transfer_preserves_an_existing_file(monkeypatch, tmp_path, body):
    serve(monkeypatch, body, content_type="image/png")
    path = tmp_path / "example.png"
    path.write_bytes(b"earlier result")
    raw = api.download_kegg_entry_by_id("C00001", str(path), format="image")
    check_failure(raw, "DownloadError")
    assert path.read_bytes() == b"earlier result"


def test_text_download_does_not_rewrite_non_utf8_data_with_replacement_characters(monkeypatch, tmp_path):
    serve(monkeypatch, b"ENTRY       C00001\n\xff\n///\n")
    path = tmp_path / "entry.txt"
    check_failure(api.download_kegg_entry_by_id("C00001", str(path)), "DownloadError")
    assert not path.exists()


def test_corrupted_png_chunk_never_reaches_disk(monkeypatch, tmp_path):
    from base64 import b64decode
    image = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")
    serve(monkeypatch, image, content_type="image/png")
    path = tmp_path / "example.png"
    check_failure(api.download_kegg_entry_by_id("C00001", str(path), format="image"), "DownloadError")
    assert not path.exists()
