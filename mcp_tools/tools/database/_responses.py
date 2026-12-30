"""Shared, dependency-free serialization for database adapter responses."""

import json
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Union


def error_response(
    error_type: str, message: str, suggestion: Optional[str] = None, *, code: Optional[str] = None,
) -> str:
    """Keep the legacy JSON envelope, including a null file_info on errors."""
    out: Dict[str, Any] = {
        "status": "error",
        "error": {"type": error_type, "message": message},
        "file_info": None,
    }
    if code:
        out["error"]["code"] = code
    if suggestion:
        out["error"]["suggestion"] = suggestion
    return json.dumps(out, ensure_ascii=False)


def read_preview(path: str, max_chars: int = 500) -> str:
    """A missing or unreadable preview is an empty string in existing clients."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as stream:
            return stream.read(max_chars)
    except Exception:  # optional display only, as in the original adapters
        return ""


def query_response(
    content: str,
    content_preview: Optional[str],
    biological_metadata: Optional[Dict[str, Any]],
    query_time_ms: int,
    source: str,
    *,
    preview_length: int,
    serializer: Optional[Callable[[Any], Any]] = None,
) -> str:
    """Format a query, allowing the provider to keep its own JSON converter."""
    out = {
        "status": "success",
        "content": content,
        "content_preview": (content_preview or content or "")[:preview_length],
        "biological_metadata": biological_metadata or {},
        "execution_context": {"query_time_ms": query_time_ms, "source": source},
    }
    return json.dumps(out, ensure_ascii=False, default=serializer)


def download_response(
    file_path: str,
    content_preview: Optional[str],
    biological_metadata: Optional[Dict[str, Any]],
    download_time_ms: int,
    source: str,
    *,
    default_format: str,
    preview_length: int,
    client_path: Callable[[Union[Path, str]], str],
) -> str:
    """Serialize an ordinary file result, keeping its provider's path policy."""
    path = Path(file_path)
    exists = path.exists()
    file_size = path.stat().st_size if exists else 0
    out = {
        "status": "success",
        "file_info": {
            "file_path": client_path(path if exists else file_path),
            "file_name": path.name,
            "file_size": file_size,
            "format": path.suffix.lstrip(".").lower() or default_format,
        },
        "content_preview": (content_preview or "")[:preview_length],
        "biological_metadata": biological_metadata or {},
        "execution_context": {"download_time_ms": download_time_ms, "source": source},
    }
    return json.dumps(out, ensure_ascii=False)
