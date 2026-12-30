"""arXiv paper download (PDF / HTML / source tarball).

VF already has `query_arxiv_tool` for search; this complements it with full-text
download. Single entry: `download_arxiv_paper_by_id(arxiv_id, out_dir, format)`.

Adapted from google-deepmind/science-skills (Apache-2.0):
- skills/literature_search_arxiv/scripts/{download_paper.py, download_paper_source.py}
"""
import os
import re
import time
from pathlib import Path
from typing import Any, Dict

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from mcp_tools.tools.database._literature import configure_retries, file_response
from mcp_tools.tools.database._responses import error_response as _error_response
from mcp_tools.tools.path_sanitizer import to_client_file_path


_PREVIEW_LEN = 500
_SOURCE = "arXiv"

# arxiv asks for 3-second polite spacing; we don't bind multiple requests here, but
# embed sensible per-request handling.
_VALID_FORMATS = {"pdf", "html", "source"}
_EXT = {"pdf": "pdf", "html": "html", "source": "tar.gz"}


def _session() -> requests.Session:
    return configure_retries(requests.Session(), HTTPAdapter, Retry)


def _success_response(file_path: str, content_preview: str, biological_metadata: Dict[str, Any], elapsed_ms: int, fmt: str) -> str:
    return file_response(
        file_path, content_preview, biological_metadata, elapsed_ms,
        source=_SOURCE, preview_len=_PREVIEW_LEN, client_path=to_client_file_path, fmt=fmt,
    )


def _build_url(arxiv_id: str, fmt: str) -> str:
    if fmt == "pdf":
        return f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    if fmt == "html":
        return f"https://arxiv.org/html/{arxiv_id}"
    # source tarball is hosted on export.arxiv.org
    return f"https://export.arxiv.org/e-print/{arxiv_id}"


def download_arxiv_paper_by_id(
    arxiv_id: str,
    out_dir: str,
    format: str = "pdf",
    timeout: int = 60,
) -> str:
    """Download an arXiv paper as PDF, HTML, or source tarball.

    `arxiv_id` may be the bare numeric ID (e.g. `2106.04559`), a version-tagged
    ID (`2106.04559v2`), or an old-style category id (`hep-th/9510017`).
    """
    t0 = time.perf_counter()
    # lstrip would remove letters from legacy categories such as astro-ph.
    arxiv_id = re.sub(r"^arxiv:\s*", "", (arxiv_id or "").strip(), flags=re.IGNORECASE)
    if not arxiv_id:
        return _error_response("ValidationError", "empty arxiv_id")
    if not re.fullmatch(r"(?:[0-9]{4}\.[0-9]{4,5}|[A-Za-z][A-Za-z0-9.-]{0,63}/[0-9]{7})(?:v[1-9][0-9]*)?", arxiv_id):
        return _error_response("ValidationError", "Expected an arXiv identifier with an optional version.")
    fmt = (format or "").strip().lower()
    if fmt not in _VALID_FORMATS:
        return _error_response("ValidationError", f"format must be one of {sorted(_VALID_FORMATS)}; got {fmt!r}")
    out_dir = str(out_dir or "").strip().rstrip(os.sep)
    if not out_dir:
        return _error_response("ValidationError", "empty out_dir")
    Path(out_dir).mkdir(parents=True, exist_ok=True)

    url = _build_url(arxiv_id, fmt)
    sess = _session()
    try:
        resp = sess.get(
            url,
            timeout=timeout,
            headers={"User-Agent": "VenusFactory2 (https://venusfactory.bio)"},
            allow_redirects=True,
        )
    except requests.RequestException as e:
        return _error_response("NetworkError", str(e))

    if resp.status_code == 404:
        return _error_response(
            "NotFound",
            f"arXiv {fmt} for id {arxiv_id} not found (404)",
            suggestion="Verify the arXiv id; HTML format only exists for newer papers.",
        )
    if resp.status_code != 200:
        return _error_response("DownloadError", f"arXiv {resp.status_code}: {resp.text[:300]}")

    if fmt == "pdf" and (
        not resp.content.startswith(b"%PDF-") or b"%%EOF" not in resp.content[-4096:]
    ):
        return _error_response(
            "DownloadError", "Received an incomplete or invalid PDF.",
            suggestion="Retry later or check the abstract page.",
        )

    safe_id = arxiv_id.replace("/", "_")
    out_path = os.path.join(out_dir, f"arxiv_{safe_id}.{_EXT[fmt]}")
    try:
        with open(out_path, "wb") as f:
            f.write(resp.content)
    except OSError as e:
        return _error_response("IOError", f"failed to write file: {e}")

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    meta = {
        "arxiv_id": arxiv_id,
        "format": fmt,
        "size_bytes": len(resp.content),
        "source_url": url,
    }
    preview = f"arXiv {fmt.upper()} {arxiv_id} — {len(resp.content)} bytes saved to {os.path.basename(out_path)}"
    return _success_response(out_path, preview, meta, elapsed_ms, fmt=fmt)


__all__ = ["download_arxiv_paper_by_id"]
