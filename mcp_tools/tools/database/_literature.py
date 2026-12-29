"""Common transport settings and file receipts for bibliographic adapters."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from requests import Session
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def configure_retries(
    session: Session,
    adapter_type: type[HTTPAdapter],
    retry_type: type[Retry],
    *,
    methods: frozenset[str] = frozenset({"GET"}),
) -> Session:
    """Keep each provider's transport classes and allowed methods explicit."""
    retries = retry_type(
        total=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=methods,
    )
    for scheme in ("https://", "http://"):
        session.mount(scheme, adapter_type(max_retries=retries))
    return session


def file_response(
    file_path: str,
    content_preview: str,
    biological_metadata: dict[str, Any],
    elapsed_ms: int,
    *,
    source: str,
    preview_len: int,
    client_path: Callable[[Path | str], str],
    fmt: str = "json",
) -> str:
    path = Path(file_path)
    exists = path.exists()
    size = path.stat().st_size if exists else 0
    return json.dumps({
        "status": "success",
        "file_info": {
            "file_path": client_path(path if exists else file_path),
            "file_name": path.name,
            "file_size": size,
            "format": fmt,
        },
        "content_preview": content_preview[:preview_len],
        "biological_metadata": biological_metadata,
        "execution_context": {"elapsed_ms": elapsed_ms, "source": source},
    }, ensure_ascii=False)
